#!/usr/bin/env python3
"""Controlled vocabulary + unit normalisation for the manuscript corpus.

This is the file that makes records extracted months apart comparable. Free text
("citrate pH6" / "10 mM citrate buffer, pH 6.0" / "citrate") must land on ONE token,
or every variance and ICC number downstream is noise.

Design rules:
  * raw text is always preserved alongside the token — nothing is lost
  * unmapped values become "other" and are LOGGED, so the vocabulary grows from real
    data rather than being guessed up front
  * coverage is DERIVED here, never written by the model, so it cannot disagree with
    the data it describes

No third-party dependencies: stdlib only.
"""
from __future__ import annotations
import re, os, unicodedata
from typing import Any

SCHEMA_VERSION = 1

# One commercial kit answers BOTH the fixation and the permeabilisation slot, which is why
# the pattern is defined once and used twice. Named products only, same rule as
# `proprietary` for retrieval buffers: a bare "fixation buffer" is an unnamed reagent and
# stays `other`.
_FIXPERM_KIT = (r"cytofix|cytoperm|fix.?/.?perm|fix(?:ation)?\s+and\s+perm\w*|maxpar\s+fix|fixation.{0,3}permeab\w*\s*"
                r"(?:kit|buffer set|solution kit)|"
                r"foxp3[^.]{0,40}(?:staining buffer set|fixation|staining kit|buffer set)|"
                r"transcription factor (?:staining )?buffer set|intraprep|inside stain|"
                r"intracellular fixation[^.]{0,20}permeab|bd\s+(?:cytofix|fix)|"
                r"(?:fixation|permeabilization)[^.]{0,20}\bkit\b|"
                # A CATALOGUED commercial buffer - "Fixation Buffer (BioLegend, 420801)",
                # "permeabilization buffer (Invitrogen; catalog #00-8333-56)" - is a named
                # kit reagent, not the bare "fixation buffer" the note above keeps as
                # `other`. The parenthetical with a 4-digit catalogue is what separates
                # them. Also "fixed and permeabilized according to kit instructions".
                # Wave 2, 2026-09-18.
                r"(?:fixation|permeabili\w*)\s+buffer\b[^.]{0,30}\([^)]*\d{4,}|"
                r"(?:fix\w*|permeabili\w*)[^.]{0,40}\bkit\s+instructions?\b|"
                r"intracellular\s+staining\s+(?:fixation|permeab\w*)|"
                r"perm(?:eabilization)?\s+wash\s+buffer|phosflow|"
                r"perm\s+buffer\s+(?:i|ii|iii|\d)")

# ---------------------------------------------------------------- vocabularies
# Order matters: the first pattern that matches wins, so put specific before general
# (tris_edta before tris; formalin_nbf before pfa's "formal…" overlap).
VOCAB: dict[str, list[tuple[str, str]]] = {
    "prep_type": [
        (r"ffpe|paraffin", "ffpe"),
        (r"formalin.fixed.*paraffin|paraffin.embedded", "ffpe"),
        # 2026-09-26: "unfixed" contains "fixed". "Serial unfixed frozen sections" matched the
        # frozen_fixed rule and inverted the fact (PMC7789286, PMC12081288). Negative
        # lookbehinds on every bare "fixed" in the two frozen_fixed rules.
        (r"unfixed|non-?fixed|without fixation|fresh(?:ly)?[- ](?:frozen|snap)", "frozen_fresh"),
        (r"(?<!un)fixed.*frozen|pfa.*frozen|frozen.*(?<!un)fixed|"
         r"(?:pfa|paraformaldehyde|formalin)[^.]{0,60}?\b(?:cryosection|cryostat|cryo-?embedded)|"
         r"\b(?:cryosection|cryostat)\w*[^.]{0,60}?\b(?:pfa|paraformaldehyde|(?<!un)fixed)", "frozen_fixed"),
        (r"(?:pfa|paraformaldehyde|formalin|perfus\w+)[^.]{0,120}?\b(?:oct\b|cryo\w*|frozen|freez\w+)|\b(?:oct\b|cryo\w*|frozen)[^.]{0,120}?\b(?:pfa|paraformaldehyde|(?<!un)fixed|perfus\w+)", "frozen_fixed"),
        (r"fresh.frozen|snap.frozen|\boct\b", "frozen_fresh"),
        # 2026-09-26: a lysate of CULTURED CELLS is cell-based, not a tissue lysate. "HEK293
        # cells were lysed in RIPA" fell through to tissue_lysate on the word "lysed" in
        # every arm (readers logged it in >20 neuroscience papers). Tried before any other
        # cell rule, and only when no tissue word appears anywhere in the raw.
        (r"^(?!.*\b(?:brain|tissues?|cortex|cortical|hippocamp\w*|spinal|muscles?|striatum|"
         r"cerebell\w*|nerves?|retina[ls]?|tumou?rs?|biops\w*|organs?|liver|kidney|spleen|"
         r"heart|lungs?|intestin\w*|colon|skin|homogenates? of)\b)"
         r".*(?:\bcells?\b|cultur\w*|\bcell line|\bhek\s?-?293|\bhela\b|sh-?sy5y|\bipsc|"
         r"\bneurons?\b|astrocytes?|microglia|fibroblasts?|transfected)"
         r"[^.]{0,80}?\b(?:lys\w*|homogeni\w*|ripa|extract\w*)", "cultured_cells"),
        (r"cultured|cell line|coverslip|chambere?d?\s+slide|monolayer|co.?culture|"
         r"\b(?:well|plate|flask|dish)e?s?\b", "cultured_cells"),
        # The commonest phrasing of all, and it used to fall to `other`, which put the
        # paper in the `unclassified` stratum and out of BOTH lab targets. A culture cue
        # (medium, serum, incubator) is required so "cells were grown in nude mice" does
        # not match. Found 2026-09-15 on batch 1.
        #
        # 2026-09-16: the "cells?|lines?" prefix was dropped. It only ever matched when the
        # extractor happened to copy a whole clause into `raw`; PMC11295014 stored the raw
        # as "grown in DMEM or RPMI" and stayed `unclassified` through two re-ingests. The
        # medium/serum/incubator cue is what excludes "grown in nude mice", not the prefix,
        # so the prefix was costing recall and buying no precision.
        (r"\b(?:grown|maintained|cultured|propagated|passaged)\b"
         r"[^.]{0,40}?\b(?:dmem|rpmi|imdm|\bham\b|\bmem\b|f-?12|medium|media|serum|fbs|"
         r"incubator|co2)\b", "cultured_cells"),
        # Dissociated tissue stained in suspension: the standard flow-cytometry and
        # sorting prep. It is NOT cultured_cells (the cells were never in culture) and NOT
        # a tissue section (nothing is embedded, dewaxed or cut), and until 2026-09-16 it
        # had no token at all, so every such paper landed in `unclassified` and counted
        # toward neither lab target. Three of the first twenty papers.
        # v15, 2026-09-22 (B2). Whole blood is the standard clinical prep and used to fall
        # into `cell_suspension`, which is defined as DISSOCIATED TISSUE. Nothing is
        # dissociated in a tube of blood: it is stained neat or after a red-cell lysis, and
        # the distinction matters for the enrichment slot below. Tried BEFORE the suspension
        # rule, which also matches "whole blood".
        # PBMCs are separated FROM whole blood; they are a cell suspension, not whole blood.
        (r"\bpbmcs?\b|peripheral blood mononuclear|ficoll|lymphoprep|density gradient",
         "cell_suspension"),
        (r"\bwhole[- ]blood\b|\banticoagulated blood\b|\bheparini[sz]ed blood\b|"
         r"\bedta (?:tube|blood)\b|\bfresh(?:ly drawn)? blood\b", "whole_blood"),
        # Clinical archival material and tissue microarrays are tissue, so they keep the
        # retrieval and thickness slots, but they are not prepared by the authors.
        (r"tissue microarray|\btmas?\b", "tissue_microarray"),
        (r"archival|retrospective(?:ly)? collected|diagnostic (?:block|specimen)s?|"
         r"pathology (?:archive|department|service)", "archival_clinical"),
        (r"single.cell suspension|cell suspension|tumou?r suspension|"
         r"suspensions? (?:of|from)\b|"
         r"(?:mechanical|enzymatic)\w*\s+(?:dissociat|digest)\w*|"
         r"(?:tumou?r|tissue|gland|organ|spleen|sample)s?[^.]{0,40}?dissociat\w+|"
         r"dissociat\w+[^.]{0,30}?\b(?:tumou?r|tissue|gland|organ|spleen|lymph node|"
         r"marrow|blood)\b|"
         r"\b(?:bone marrow|splenocytes?|thymocytes?|peripheral blood|whole blood|pbmcs?|buffy coat|"
         r"thymocyte|lymph node cells?)\b", "cell_suspension"),
        # 3D culture. Not a section and not a suspension, but like both it is never dewaxed,
        # so it has no antigen-retrieval slot. cell_based, same logic as cell_suspension.
        (r"organoid|spheroid|tumou?rsphere|mammosphere|matrigel\s+dome", "organoid"),
        # WB on a tissue homogenate. Tissue-derived, but nothing is sectioned, so it
        # contributes no retrieval or thickness row either.
        (r"lysate|lysis buffer|\blysed\b|radioimmunoprecipitation\s+assay\s+buffer|homogeni[sz]|whole[- ]tissue protein|tissue extract|protein(?:s)? (?:were |was )?extracted", "tissue_lysate"),
        (r"whole.mount", "whole_mount"),
        # RULING 9 (Rami, 2026-09-17). "Tissues were fixed in 4% PFA and sectioned at
        # 5 um", with no paraffin, no OCT and no mention of freezing. Neither `ffpe` nor
        # `frozen_fixed` can be asserted without inventing an embedding step, so this used
        # to fall to `other` - and `other` belongs to NEITHER stratum, so five papers doing
        # unambiguous tissue-section IHC counted toward neither lab target and dropped out
        # of the sampling frame entirely. That is worse than either wrong answer.
        #
        # This token asserts only what the paper says: it is a tissue section, and the
        # embedding is not stated. It sits LAST among the tissue patterns so `ffpe`,
        # `frozen_fixed` and `frozen_fresh` always win when their cues are present, and it
        # requires a physical sectioning cue so "optical sections" on a confocal stack of
        # PFA-fixed cultured cells does not match.
        # A tissue microarray is a section by construction. It used to fall to `other`,
        # which belongs to neither stratum, so a TMA paper counted toward neither lab
        # target - the same failure ruling 9 was written to stop. Placed with the other
        # tissue_section_unspecified branches, AFTER ffpe/frozen, so an FFPE TMA still
        # maps to ffpe. PMC10851928, wave 2, 2026-09-18.
        (r"tissue\s+microarray|\btmas?\b", "tissue_section_unspecified"),
        (r"(?:pfa|paraformaldehyde|formalin|formaldehyde)[^.]{0,120}?"
         r"\b(?:section(?:ed|s|ing)?\b|cut\s+(?:at|into|to)\b|microtome|vibratome|"
         r"\d+(?:\.\d+)?\s*(?:\u00b5m|um|micron)\w*\s+sections?)|"
         r"\b(?:section(?:ed|s|ing)?\b|microtome|vibratome)[^.]{0,120}?"
         r"\b(?:pfa|paraformaldehyde|formalin|formaldehyde)\b|"
         # ...and the version with no fixative named either: "the tissue sections were
         # dehydrated, repaired with citrate antigen". Still unambiguously a section, still
         # no embedding stated. PMC11181528, wave 2. A `deparaffin` cue is NOT here - that
         # one names paraffin and belongs to `ffpe`.
         r"\btissue\s+sections?\b[^.]{0,80}?\b(?:dehydrat|rehydrat|mounted|stained)|"
         r"\b(?:dehydrat|rehydrat)\w*[^.]{0,60}?\btissue\s+sections?\b",
         "tissue_section_unspecified"),
    ],
    # ------------------------------------------------------------------ companion stains
    # RULING (Rami, 2026-09-17): non-antibody stains run alongside the antibody work are
    # RECORDED but COUNTED FOR NOTHING. They never enter coverage, MDAR or any antibody
    # denominator. The study is about antibody staining; "they also ran H&E" is cheap to
    # capture now and impossible to recover later, so the middle option was taken over
    # dropping them and over making lectins first-class probes.
    #
    # Nuclear counterstains (DAPI, Hoechst) are deliberately NOT here: they are part of a
    # fluorescence readout, already visible in `detection`, and putting them here would
    # bury the real signal under one row per IF paper in the corpus.
    "companion_stain": [
        # H&E first - otherwise "haematoxylin and eosin" matches the hematoxylin-only rule.
        (r"h\s*(?:&|and|\+)\s*e\b|h(?:a)?ematoxylin\s*(?:&|and|\+)\s*eosin|"
         r"eosin\s*(?:&|and|\+)\s*h(?:a)?ematoxylin", "h_and_e"),
        (r"h(?:a)?ematoxylin", "hematoxylin"),
        (r"\beosin\b", "eosin"),
        # Full plant names are unambiguous. The abbreviations are not - DBA is also a mouse
        # strain, WGA is also whole-genome amplification, PNA is also peptide nucleic acid -
        # so they only fire with a lectin/agglutinin cue in the same string.
        (r"lectin|agglutinin|lotus\s+tetragonolobus|dolichos\s+biflorus|"
         r"ulex\s+europaeus|concanavalin", "lectin"),
        (r"\b(?:ltl|dba|uea-?1?|wga|pna|cona)\b[^.]{0,40}?\b(?:lectin|agglutinin)\b|"
         r"\b(?:lectin|agglutinin)\b[^.]{0,40}?\b(?:ltl|dba|uea-?1?|wga|pna|cona)\b|"
         # ...and the abbreviation used as a STAIN with the word lectin nowhere:
         # "Alexafluor 647-conjugated WGA membrane stain" (PMC12581312). The
         # whole-genome-amplification decoy still fails - a WGA library is never
         # "conjugated" and never a "membrane stain". 2026-09-18.
         r"\b(?:wga|ltl|dba|uea-?1?|pna|cona)\b[^.]{0,40}?"
         r"\b(?:membrane\s+stain|stain\w*|conjugat\w*|histochem\w*)\b",
         "lectin"),
        (r"masson|trichrome|sirius red|oil red|alcian blue|von kossa|toluidine blue|"
         r"congo red|cresyl violet|giemsa|\bsafranin\b|nissl|"
         r"periodic acid[^.]{0,20}schiff|\bpas\b[^.]{0,15}stain", "special_stain"),
        (r"\btunel\b|terminal deoxynucleotidyl transferase.{0,30}nick.end|in\s*situ\s+cell\s+death\s+detection", "tunel"),
        (r"rnascope|in[\s-]*situ\s+hybrid|\bfish\b|smfish|bascope", "ish"),
    ],
    "retrieval_method": [
        (r"heat.induced|heat.mediated|heat.retriev|\bhier\b|\bheir\b|microwave|"
         r"pressure.?cook|pressure.?kettle|pressure.?pot|high.?pressure|autoclave|"
         r"water bath|boil|steam|decloak", "hier"),
        # `heir` is the transposition authors and readers both make for HIER, and it
        # is frequent enough to matter; a "pressure kettle" or "pressure pot" is the
        # same device as a pressure cooker. Both fell to `other`. 2026-09-17.
        # "heat-mediated antigen retrieval" (Leica Bond wording) and "high-pressure
        # incubation" (Akoya Opal wording) are the same technique as "heat-induced" and
        # "pressure cooker". Both fell to `other` on batch 2.
        (r"proteinase|protease|trypsin|pepsin|enzymatic|pier", "pier"),
        (r"\bno\b.*retriev|without.*retriev|not required", "none"),
    ],
    "retrieval_buffer": [
        # \b on "te buffer" is NOT optional: without it "ciTRATE BUFFER" matches and every
        # citrate paper is silently recorded as Tris-EDTA. Found 2026-09-13 on a synthetic
        # corpus that was 50/50 citrate/TE and came back 100% tris_edta.
        (r"tris.?edta|tris/edta|\bte buffer\b|\btris\b[^.;]{0,40}?\bedta\b|\bedta\b[^.;]{0,40}?\btris\b", "tris_edta"),
        # "10 mmol/L Tris with 1 mmol/L EDTA (pH 9)" is TE pH 9 written out in
        # words. The old pattern allowed ONE character between the two names, so
        # it fell through to the EDTA-only rule below and merged standard TE
        # retrieval into the EDTA bucket. Found 2026-09-16 on PMC11063688.
        (r"(?<![a-z])edta", "edta"),          # allows Na2EDTA, blocks a longer word
        # "citric acid solution" is the same reagent written the other way, and fell to
        # `other` on the first paper of wave 2 (PMC11783750). 2026-09-17.
        (r"citrat|citric\s+acid", "citrate"),
        (r"(?<![a-z])tris", "tris"),
        # A retrieval solution given ONLY as a vendor code - "pH 9.0 (ZLI-9069)" - names
        # no chemistry at all, which is exactly what `proprietary` is for. Without this
        # it fell to `other`, the bucket that means "we do not know", conflating an
        # undisclosed commercial buffer with an unusual home-made one. The chemistry
        # patterns above are tried first, so a paper that DOES state the composition
        # still maps to it. Found 2026-09-16 on PMC12502561.
        (r"(?:retriev\w+|unmask\w+|epitope)[^\n]{0,40}?\(\s*[a-z]{2,4}[- ]?\d{3,}\s*\)|"
         r"\(\s*[a-z]{2,4}[- ]?\d{3,}\s*\)[^\n]{0,30}?(?:retriev\w+|unmask\w+)",
         "proprietary"),
        # LAST on purpose: a named commercial solution whose composition the paper DOES
        # state ("antigen unmasking solution, citrate-based") must still map to citrate.
        # Only the ones that name a product and nothing else land here. Separating these
        # from `other` matters because `other` means "an unusual buffer" while this means
        # "the vendor will not say" - on automated platforms that is most of the corpus.
        # NAMED products only. A bare "antigen retrieval buffer" with no name is unspecified,
        # which is `other` - the distinction this token exists to make would be lost if the
        # pattern swallowed it.
        (r"epitope retrieval solution|\ber[12]\b|target retrieval|\bcc1\b|\bcc2\b|"
         r"cell conditioning|antigen unmasking solution|unmasking solution|decloaker|"
         r"epitope retrieval\s*[12]\b|\ber[12]\b|\bcc1\b|\bcc2\b|"
         r"\bbond\b[^.]{0,30}retriev", "proprietary"),
    ],
    # A named commercial fix/perm kit is a REAL answer, not a missing one. "Cells were
    # fixed and permeabilized with the BD Cytofix/Cytoperm kit" tells a reader exactly
    # what to buy and is more reproducible than "4% PFA" with no time or temperature — but
    # it was falling to `other`, the bucket that means "we do not know". Both slots get the
    # token because one kit answers both, which is also why the pair is so common in flow
    # cytometry. The named-product rule from `proprietary` applies: a bare "fixation
    # buffer" or "permeabilization buffer" is NOT a kit, it is an unnamed reagent, and it
    # stays `other`. Added 2026-09-16.
    "fixation_agent": [
        (r"neutral buffered formalin|\bnbf\b|\bformalin\b", "formalin_nbf"),   # bare "formalin-fixed" used to fall through to `other`
        (r"paraformaldehyde|\bpfa\b", "pfa"),
        (r"formaldehyde", "pfa"),
        (r"methanol|meoh", "methanol"),
        (r"aceton", "acetone"),
        (r"glutaraldehyde", "glutaraldehyde"),
        (r"\bunfixed\b|no fixation", "none"),
        (_FIXPERM_KIT, "commercial_kit"),
    ],
    "perm_agent": [
        (r"triton", "triton_x100"),
        (r"tween", "tween20"),
        (r"saponin", "saponin"),
        (r"digitonin", "digitonin"),
        (r"methanol|meoh", "methanol"),
        (r"\bno\b.*permeab|without.*permeab", "none"),
        (_FIXPERM_KIT, "commercial_kit"),
    ],
    "blocking_agent": [
        (r"fc.?(receptor)?.?block|cd16|cd32|tru-?e?stain\s*fcx?|fc\s*receptor\s*binding\s*inhibitor|mouse\s*bd\s*fc\s*block", "fc_block"),
        # Two bugs, both found 2026-09-16 on PMC12039099. BioLegend spells its
        # product TruStain FcX, with no "e", so the commonest Fc block in the
        # literature did not match; and the last two branches carried \\s inside
        # an r-string, i.e. a literal backslash, so they could never match.
        (r"normal\s+\w+\s+serum|\b(?:goat|donkey|horse|rabbit|rat|mouse|sheep)\s+normal\s+serum|"
         r"\bnormal\s+(?:goat|donkey|horse|rabbit|rat|sheep)\b|"
         r"\b(?:goat|donkey|horse|rabbit|rat|mouse|sheep|chicken|human|fetal bovine|calf)\s+serum\b|"
         r"\bngs\b|\bnds\b|\bnhs\b|\bfbs\b", "normal_serum"),
        (r"\bcasein\b", "casein"),   # a protein block in its own right (Vector SP5020, and home-made 10% w/v); it was
        # landing in `other`, which is the bucket that means "we do not know"
        (r"\bbsa\b|bovine serum albumin", "bsa"),
        (r"milk|blotto", "milk"),
        # A peroxidase QUENCH is not a protein block - it stops endogenous peroxidase, a
        # different purpose entirely. Recording it as `blocking` corrupted the blocking
        # statistic; not recording it made a paper that described a step look like one that
        # did not. It has its own token and is excluded from the blocking coverage test.
        # Rami's ruling, 2026-09-16. Tried BEFORE commercial_block, because "peroxidase
        # blocking reagent" would otherwise match that rule's `blocking\s+reagent` branch.
        (r"h\s*2\s*o\s*2|hydrogen\s*peroxide|peroxidase\s*(?:block|quench|inhibit)|"
         r"endogenous\s*peroxidase|dual\s*endogenous\s*enzyme|bloxall",
         "peroxidase_quench"),
        (r"protein block|superblock|background sniper|power\s?block|commercial|ready.to.use|\brtu\b|"
         r"blocking\s+(?:buffer|solution|reagent)", "commercial_block"),
        # LAST in this list on purpose: "5% milk blocking buffer" must still be milk.
    ],
    "wash_buffer": [
        (r"\btbs.?t\b|tbs.?\btween|tris.buffered.*\btween|\btween.*\btbs\b|\btween.*tris.buffered|\btbs\b[^;\n]{0,40}?\btween", "tbst"),
        (r"\bpbs.?t\b|pbs.?\btween|phosphate.*\btween|\btween.*\bpbs\b|\btween.*phosphate|\bpbs\b[^;\n]{0,40}?\btween", "pbst"),
        # "TBS containing 0.1% Tween 20" - buffer first, detergent later in the
        # sentence - matched neither direction and recorded as plain TBS/PBS. The
        # mirror case was fixed in v3; this is the other half. 2026-09-16.
        # "0.1% Tween-20 in PBS" used to match \bpbs\b and record as plain `pbs` -
        # a silent one-directional undercount of pbst, not an unmapped term.
        (r"\btbs\b|tris.buffered", "tbs"),
        # "tween" inside "between" made "PBS between all steps" read as PBS-Tween
        # (\btween above, 2026-09-26). HBSS is Hanks' balanced salt solution, not PBS; it
        # now falls to `other` rather than being recorded as a buffer it is not.
        (r"\bd?pbs\b|phosphate.buffered|\bdulbecco's phosphate", "pbs"),
    ],
    "detection": [
        (r"\bdab\b|diaminobenzidine", "dab"),
        # Near-infrared western blot is a real detection chemistry in its own right - not
        # ECL, not fluorescence microscopy. Tried BEFORE `fluorescent` since 2026-09-26:
        # "fluorescence imaging system (LI-COR Odyssey)" was recording as fluorescent.
        (r"irdye|odyssey|li-?cor|near.?infrared|\b800cw\b|\b680(?:rd|lt)\b",
         "near_infrared"),
        (r"fluoresc|fluoroph|fluorochrom|alexa|cy\d|fitc|\bdylight\b|confocal|\bclsm\b|\bdapi\b|"
         r"coralite|brilliant violet|\bbv\d{3}\b|\bbuv\d{3}\b|\bbb\d{3}\b|"
         r"\bapc\b|\bpe\b|\bpe-?cy\d|\bpercp\b|\bpacific blue\b|vioblue|"
         r"viogreen|\bef\d{3}\b|efluor|starbright|tsa\s*\d{3}|\bopal\b|hoechst|"
         r"\bgfp\b|\bmcherry\b|tdtomato", "fluorescent"),
        (r"\becl\b|chemilumin|supersignal|super\s*signal|west\s+(?:femto|pico|dura|atto)|"
         r"clarity\s+western|immobilon\s+(?:western|forte|crescendo|classico)|luminata|"
         r"lumi-?light|amersham\s+ecl|x-?ray\s+film", "ecl"),
        # X-ray film is chemiluminescence by construction - you cannot expose film to a
        # fluorescent scan - so it names the chemistry even when "ECL" is not written
        # (PMC11753377). An IMAGER name does not: iBright and ChemiDoc read both
        # chemiluminescence and fluorescence, so they stay `other`, which is the bucket
        # that means "we do not know". 2026-09-18.
        # "SuperSignal West Femto Substrate" is an ECL substrate and used to fall to `other`,
        # while "Clarity Western ECL substrate" mapped, so two papers using the same
        # chemistry were recorded differently. Found 2026-09-15 on batch 1.
        (r"fast\s?red|alkaline phosphatase|\bap\b.*red", "ap_fast_red"),
        # A NAMED commercial detection system whose chromogen the vendor does not state -
        # "BOND Polymer Refine Detection (DS9800)", "EnVision FLEX", "UltraView", "OptiView".
        # Identifying the chemistry precisely is not the same as failing to state it, and
        # rule 4 was forcing these to `null`. Same argument that gave retrieval.buffer its
        # `proprietary` token in v3. Tried LAST, so a paper that DOES name the chromogen
        # still maps to it. Rami's ruling, 2026-09-16.
        (r"bond\s*polymer|polymer\s*refine|envision(\s*flex)?|ultraview|optiview|"
         r"powervision|mach\s*\d|dako\s*real|novolink|impress|vectastain\s*elite|"
         r"opal\s*automation", "proprietary"),
    ],
    "host": [
        (r"\bmouse\b|murine", "mouse"), (r"\brabbit\b", "rabbit"), (r"\brat\b", "rat"),
        (r"\bgoat\b", "goat"), (r"\bdonkey\b", "donkey"), (r"\bsheep\b", "sheep"),
        (r"\bchicken\b", "chicken"), (r"\bhorse\b", "horse"),
        (r"guinea.?pig", "guinea_pig"), (r"\bhuman\b", "human"),
    ],
    # HOW the antibody was shown to bind what it claims to bind. The second reporting axis,
    # added 2026-09-16 after PMC8024350's Nature reporting summary turned out to state, per
    # antibody, that Gpx4 was validated by CRISPR knockout, xCT by siRNA knockdown, AGPAT2
    # and AGPAT3 by knockdown, YAP1 and cMyc by overexpression, and Acsl4 by the supplier.
    # None of that had anywhere to go: the schema had no field, MDAR does not ask, and it
    # survived only in extraction.gaps. The Nature-family reporting summary asks every
    # author for it, so it is collectable at scale and nobody has measured it.
    #
    # `supplier` is deliberately its own token and NOT counted with the rest: "validated by
    # the manufacturer" is a delegation, not evidence the authors produced, and the whole
    # point of the field is to separate the two.
    "ab_validation": [
        (r"knock\s?-?(?:ing|ed|s)?\s?out|\bko\b|crispr|cas9", "knockout"),
        (r"knock\s?-?(?:ing|ed|s)?\s?down|\bsi\s?rna\b|\bsh\s?rna\b|silenc|"
         r"deplet|morpholino", "knockdown"),
        # "knock.?out" allowed ONE character between the words, so "knocking out" and
        # "knocked out" — how authors actually write it in a reporting summary — matched
        # nothing and fell through to `supplier`, which is tried last and catches any
        # sentence that also mentions the manufacturer. That silently converted author-run
        # evidence into a delegation, on the one axis where the distinction is the whole
        # point. PMC8058071's Rac1b ("validated ... in this study in Rac1b depleted
        # organoids") and PMC12589638's CRISPR validation both did this. 2026-09-16.
        (r"over.?express|ectopic", "overexpression"),
        (r"peptide (?:block|competition|absorption)|blocking peptide|pre.?absor", "peptide_block"),
        (r"isotype", "isotype_control"),
        # By a wide margin the commonest answer in a Nature reporting summary's
        # Validation box, and it was falling to `other`.
        # 2026-09-26: tried BEFORE `controls`. "Omission of the primary antibody served as a
        # negative control" is a secondary-only control; it was matching "negative control"
        # first and recording as a control tissue, which is a different claim.
        (r"secondary.only|no.primary|omi(?:ssion|tt\w*) (?:of )?(?:the )?primary|"
         r"primary (?:antibod\w+|antisera?|serum) (?:was|were) omitted|"
         r"without (?:the )?primary|in the absence of (?:the )?primary|"
         r"replac\w+ (?:the )?primary|primary[- ]omitted|no[- ]primary",
         "secondary_only"),
        # The prompt has offered `titration` (v14) and `fmo` (v12) since those versions,
        # but no pattern produced either, so every reader's correct token became `other`.
        (r"fluorescence.minus.one|\bfmo\b", "fmo"),
        (r"titrat", "titration"),
        (r"positive and negative control|positive control|negative control|"
         r"knockout control|\bcontrol (?:tissue|sample|cells?|lysate)s?\b", "controls"),
        (r"secondary.only|no.primary|omission of (?:the )?primary|"
         r"absence of (?:the )?signal|no signal (?:was )?(?:detected|observed)",
         "secondary_only"),
        (r"genetic (?:model|control)|null (?:mouse|mice|cells?)", "knockout"),
        # Tried LAST: "validated by the supplier" is the residual case, and a sentence that
        # names a knockout AND the supplier should record the knockout.
        (r"suppli|manufactur|vendor|commercially available|characterization data|https?://|www\\.|product (?:page|page url|website)|datasheet", "supplier"),
    ],
}

UNMAPPED: list[tuple[str, str]] = []   # (field, raw) — flushed by ingest.py


def _clean(s: Any) -> str:
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s))
    return re.sub(r"\s+", " ", s).strip().lower()


# The schema and the extraction prompt name these slots with a dot; VOCAB keys them with
# an underscore. Accept both, so a reader checking `token("fixation.agent", ...)` gets the
# answer the documentation promised rather than "other".
_FIELD_ALIAS = {
    "fixation.agent": "fixation_agent",
    "permeabilization.agent": "perm_agent",
    "permeabilization_agent": "perm_agent",
    "blocking.agent": "blocking_agent",
    "washes.buffer": "wash_buffer",
    "retrieval.buffer": "retrieval_buffer",
    "retrieval.method": "retrieval_method",
    "sample.prep_type": "prep_type",
    "detection.value": "detection",
    "validation.kind": "ab_validation",
}


def token(field: str, raw: Any) -> str | None:
    """Map raw text onto a controlled token. Unmapped non-empty text → 'other' (logged).

    An unknown FIELD raises. It used to fall through `VOCAB.get(field, [])` and return
    "other" — the same answer as "this text maps to nothing" — so anyone testing a mapping
    by hand got a confident wrong answer from a typo. The documented names are dotted
    (`fixation.agent`) while the keys here are underscored (`fixation_agent`), which makes
    that typo the likely case rather than a rare one, and three readers hit it. Dotted names
    are accepted as an alias rather than punished. 2026-09-16.
    """
    field = _FIELD_ALIAS.get(field, field)
    if field not in VOCAB:
        raise KeyError(f"normalize.token: no vocabulary named {field!r}; "
                       f"known fields are {', '.join(sorted(VOCAB))}")
    txt = _clean(raw)
    if not txt:
        return None
    for pattern, tok in VOCAB.get(field, []):
        if re.search(pattern, txt):
            return tok
    UNMAPPED.append((field, txt))
    return "other"


def norm_host(raw: Any) -> str | None:
    """Host species of an antibody. "goat anti-rabbit" is raised in GOAT, not rabbit —
    a plain vocabulary lookup returns whichever species sits earlier in the VOCAB list and
    is wrong roughly half the time on secondaries, which are almost always written this way.
    So: whatever precedes "anti-" is the host; only if there is nothing usable there do we
    fall back to scanning the whole string ("raised in rabbit")."""
    txt = _clean(raw)
    if not txt:
        return None
    head = re.split(r"\banti[\s-]?", txt, maxsplit=1)[0].strip()
    if head:
        for pattern, tok in VOCAB["host"]:          # deliberately not token(): a miss here
            if re.search(pattern, head):            # is normal and must not log as unmapped
                return tok
    return token("host", txt)


def settle_retrieval_method(raw: Any, temp_c: float | None) -> tuple[str | None, bool]:
    """(token, inferred). Most Methods sentences never write "heat-induced" or "HIER" —
    they write "citrate buffer pH 6.0, 20 min at 98 °C" and leave the reader to infer it.
    Scoring that as `other` throws the field away on a majority of real papers.

    So: an explicit keyword wins and is never marked inferred. Otherwise a stated retrieval
    at >=80 °C is recorded as `hier` with inferred=True, so any analysis can exclude
    inferred values and see whether the conclusion moves."""
    txt = _clean(raw)
    if not txt:
        return None, False
    for pattern, tok in VOCAB["retrieval_method"]:
        if re.search(pattern, txt):
            return tok, False
    if temp_c is not None and temp_c >= 80:
        return "hier", True
    UNMAPPED.append(("retrieval_method", txt))
    return "other", False


# ------------------------------------------------------------------ units
_SPECIES = [
    (r"homo sapiens|\bhuman\b", "human"),
    (r"mus musculus|\bmouse\b|\bmice\b|murine", "mouse"),
    (r"rattus|\brats?\b", "rat"),
    (r"danio rerio|zebrafish", "zebrafish"),
    (r"drosophila|fruit ?fly|\bd\.? ?melanogaster\b", "drosophila"),
    (r"c\.? ?elegans|caenorhabditis", "c_elegans"),
    (r"xenopus", "xenopus"),
    (r"gallus|\bchicken\b|\bchick\b", "chicken"),
    (r"sus scrofa|\bpigs?\b|porcine", "pig"),
    (r"bos taurus|bovine|\bcows?\b", "bovine"),
    (r"macaca|rhesus|cynomolgus|non.?human primate", "macaque"),
    (r"\brabbits?\b|oryctolagus", "rabbit"),
    (r"\bdogs?\b|canine", "dog"),
    (r"\bhamsters?\b|cricetulus", "hamster"),
    (r"\byeast\b|saccharomyces", "yeast"),
]


def norm_species(raw: Any) -> str | None:
    """The species of a cell line or an animal — NOT the antibody-host vocabulary.

    `host` exists to say which animal an antibody was raised in, so it knows ten mammals
    and `token()` returns "other" for everything else. Running a cell line's or an animal's
    species through it turned every Drosophila, zebrafish, C. elegans and Xenopus entry
    into "other" and filed the real organism name in unmapped.txt as an unknown antibody
    host. Found 2026-09-16 on PMC8683086, whose two fly stocks both stored as "other".

    An unrecognised organism KEEPS ITS OWN NAME here rather than collapsing to "other":
    for a species, losing the name is worse than not having a token for it.
    """
    txt = _clean(raw)
    if not txt:
        return None
    for pat, tok in _SPECIES:
        if re.search(pat, txt):
            return tok
    return txt


def to_minutes(raw: Any) -> float | None:
    """'overnight' → 960, '1 h' → 60, '30 min' → 30, '2 days' → 2880, '90 s' → 1.5."""
    txt = _clean(raw)
    if not txt:
        return None
    # "on ice" is not overnight.
    #
    # The old pattern was `\bo/?n\b` against a LOWERCASED string, so the English word "on"
    # matched it: "incubated on ice", "placed on the staining module", "on a shaker" all
    # returned 960 minutes. Worse, this test runs before the explicit-duration search, so
    # "incubated on ice for 30 min" returned 960 rather than 30 - a wrong value, not just a
    # spurious one. Found 2026-09-20 while smoke-testing the v13 slot lists; it had reached
    # only 2 stored records, because slot `raw` strings are short, but a corpus that claims
    # its parameters are auditable cannot carry a rule like this.
    #
    # `overnight` and `over night` are words and stay case-insensitive. The bare abbreviation
    # is only ever written in capitals, so it is matched against the ORIGINAL string.
    orig = re.sub(r"\s+", " ", str(raw))
    # The SLASH or the DOTS are what distinguish the abbreviation from the English word, so
    # "o/n" and "o.n." count in any case; only the bare two-letter form has to be capitals.
    if re.search(r"overnight|over\s+night|\bone\s+night\b|\bo2n\b|"
                 r"\bo\s*/\s*n\b|\bo\.\s*n\.", txt) or \
       re.search(r"(?<![A-Za-z])ON(?![A-Za-z])", orig):
        return 960.0                      # 16 h — the conventional reading; raw is kept
    # 2026-09-26, two changes, both from readers across all three arms.
    # (1) A stated RANGE is no longer turned into its midpoint. "2-3 h" became 150 min and
    #     "12-24 h" 1080 min - numbers no paper wrote. The range goes to `time_min_range`
    #     (see `minutes_range`) and the scalar stays empty; `slot_parameterised` counts a
    #     range as specified, which it is.
    # (2) The bare unit "m" is gone. The text is lowercased first, so "0.1 M phosphate
    #     buffer" read as a 0.1-minute fixation - the single most-reported fault in the
    #     neuroscience arm. Nobody writes minutes as a bare "m" in a Methods section.
    if minutes_range(raw):
        return None
    m = re.search(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|minutes?|mins?|seconds?|secs?|s|days?)\b", txt)
    if m:
        return _unit_min(float(m.group(1)), m.group(2))
    return None


_RX_TIME_RANGE = re.compile(
    r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*(?:(hours?|hrs?|h|minutes?|mins?|seconds?|secs?|s|days?)\s*)?"
    r"(?:-|–|—|to)\s*(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|minutes?|mins?|seconds?|secs?|s|days?)\b")


def minutes_range(raw: Any) -> list | None:
    """'2-3 h' -> [120, 180]; '30 min to 2 h' -> [30, 120]. None if no range is stated."""
    m = _RX_TIME_RANGE.search(_clean(raw))
    if not m:
        return None
    lo, u1, hi, u2 = float(m.group(1)), m.group(2) or m.group(4), float(m.group(3)), m.group(4)
    a, b = _unit_min(lo, u1), _unit_min(hi, u2)
    return [a, b] if a < b else None


def _unit_min(v: float, unit: str) -> float:
    """Unit strings now arrive spelled out ("hours", "seconds"), so test the first
    letter in order minute-before-second: "min"/"minutes"/"m" -> minutes, and only a
    bare s/sec/second is a second."""
    unit = unit.rstrip(".").lower()
    if unit.startswith("h"):
        return v * 60
    if unit.startswith("d"):
        return v * 1440
    if unit.startswith("m"):
        return v
    if unit.startswith("s"):
        return v / 60
    return v


def to_celsius(raw: Any) -> float | None:
    """'RT' → 20, '4 °C' → 4, '37C' → 37. 'on ice' → None, see `temp_on_ice`."""
    txt = _clean(raw)
    if not txt:
        return None
    if re.search(r"\brt\b|room temp|ambient", txt):
        return 20.0
    # v15, 2026-09-22 (B9), Rami's ruling: "on ice should be its own". It was mapped to
    # 4 C, and it is not 4 C. A melting-ice slurry sits at 0 C and drifts; a 4 C cold room
    # or fridge is a different condition, and equating them puts a number in the record
    # that the paper never wrote. It is the commonest temperature statement in flow
    # cytometry, so the equation was not rare. `on_ice` is now recorded as its own state by
    # `temp_on_ice` below, and the numeric field is left empty.
    if re.search(r"\bon ice\b|ice.cold", txt):
        return None
    # A bare "c" after a number is a temperature only when the number stands alone:
    # "CD11c" read as 11 C and "Ly-6C" as 6 C in the flow-cytometry panels of the
    # immunology arm. 2026-09-26.
    m = re.search(r"(?<![#\w.\-/])(-?\d+(?:\.\d+)?)\s*(?:°\s*c\b|º\s*c\b|c\b|degrees?\b|deg\b)", txt)
    if not m:
        return None
    v = float(m.group(1))
    # 2026-09-26: a catalogue number ending in C ("#10000C") read as 10,000 degrees. A
    # temperature outside the range any staining protocol uses is not a temperature.
    return v if -200.0 <= v <= 140.0 else None   # pressure cookers run at 121-125 C


def temp_on_ice(raw: Any) -> bool:
    """The paper stated a temperature and the temperature was ice. See `temperature_c`."""
    return bool(re.search(r"\bon ice\b|ice.cold", _clean(raw)))


_RX_PCT_RANGE = re.compile(r"(\d+(?:\.\d+)?)\s*%?\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)\s*%")


def percent_range(raw: Any) -> list | None:
    m = _RX_PCT_RANGE.search(_clean(raw))
    if not m:
        return None
    lo, hi = float(m.group(1)), float(m.group(2))
    return [lo, hi] if lo < hi else None


# A-0085 fix 4 (A-0071 item 3, A-0064 item 4.5). A section thickness given as a RANGE left
# `value` null, and the coverage line tested `value is not None`, so a paper that states its
# thickness scored as not stating it. PMC12645481: "14-20 µm thick sections".
_RX_UM_RANGE = re.compile(
    # every dash Unicode offers, because PMC10439160 writes "4-5 µm" with U+2212 MINUS SIGN
    # and the main session's expected count of six applications is what exposed the omission
    r"(\d+(?:\.\d+)?)\s*(?:µm|μm|um\b|micron\w*)?\s*"
    r"(?:[-‐‑‒–—―−]|to)\s*"
    r"(\d+(?:\.\d+)?)\s*(?:µm|μm|um\b|micron\w*)",
    re.I,
)


def micron_range(raw: Any) -> list | None:
    """A stated thickness range, as [lo, hi]. None when the text states no range."""
    m = _RX_UM_RANGE.search(_clean(raw))
    if not m:
        return None
    lo, hi = float(m.group(1)), float(m.group(2))
    return [lo, hi] if lo < hi else None


def section_um_stated(section_um: Any) -> bool:
    """Whether a section thickness is stated: a single value, a stored range, or a range in
    the raw text. Deliberately NOT true for a stated-but-numberless raw such as "thin
    sections" - naming a step is not specifying it, which is the distinction the covered and
    specified readings rest on."""
    d = section_um or {}
    if not isinstance(d, dict):
        return False
    if d.get("value") is not None:
        return True
    if d.get("value_range"):
        return True
    return micron_range(d.get("raw")) is not None


# The agent word a percentage belongs to, per slot. "PBS with 0.3% Triton and 5% goat
# serum" is a 5% serum block; the old parser took the FIRST percentage in the sentence and
# stored 0.3. 2026-09-26.
_PCT_AGENT = {
    "blocking": r"serum|\bbsa\b|albumin|milk|casein|gelatin|block\w*|\bngs\b|\bnds\b|\bfbs\b|\bfcs\b|"
                r"\b(?:goat|donkey|horse|rabbit|mouse|rat|sheep|calf|human)\b",
    "permeabilization": r"triton|tween|saponin|digitonin|np-?40|methanol|igepal",
    "fixation": r"pfa|paraformaldehyde|formalin|formaldehyde|glutaraldehyde|methanol|acetone|ethanol",
}


def to_percent(raw: Any, slot: str | None = None) -> float | None:
    txt = _clean(raw)
    if percent_range(txt):
        return None
    hits = [(m.start(), m.end(), float(m.group(1)))
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*%", txt)]
    if not hits:
        return None
    if slot in _PCT_AGENT and len(hits) > 1:
        rx = re.compile(_PCT_AGENT[slot])
        for i, (a, b, v) in enumerate(hits):
            # the agent named after the number and before the next percentage
            # ("5% goat serum"), within 40 characters
            end = min(b + 40, hits[i + 1][0] if i + 1 < len(hits) else len(txt))
            if rx.search(txt[b:end].split(";")[0]):
                return v
        for i, (a, b, v) in enumerate(hits):
            # the agent named just BEFORE the number ("formalin 1%", "BSA 3%")
            start = max(a - 20, hits[i - 1][1] if i else 0)
            if rx.search(txt[start:a]):
                return v
        return None            # several percentages, none attached to this slot's agent
    return hits[0][2]


def to_ph(raw: Any) -> float | None:
    m = re.search(r"ph\s*=?\s*(\d+(?:\.\d+)?)", _clean(raw))
    return float(m.group(1)) if m else None


_DIL_FIELDS = ("ratio", "ratio_range", "ug_ml", "ug_ml_range", "mg_ml", "ul_per_volume",
               "ug_per_test", "ug_per_1e6_cells", "molar_nm", "ready_to_use",
               "titrated_not_reported")

# Rami's ruling, 2026-09-22 (B8). 430 STATED dilutions carried no storable value, 271 in 41
# cancer papers and 159 in 30 immunology papers, and the corpus was scoring them as gaps.
# Most of them are not gaps. "RTU", "5 ul/test", "0.25 ug per million cells" and "60 nM" are
# specifications; the schema simply had two units and the literature uses six. The immunology
# dilution rate of 24.2% against cancer's 57.1% is partly this, for the same reason the
# identifier gap is partly a vocabulary difference: we were measuring how a field talks and
# calling it how a field reports.
#
# The one that stays a gap is `titrated_not_reported`. "Antibodies were used at optimal
# concentrations" tells a replicator that a titration happened and withholds its result,
# which is a different and more interesting failure than saying nothing at all, so it is
# recorded as its own countable state rather than folded into either side.
_RX_RATIO = re.compile(r"1\s*[:/]\s*(\d[\d,]*)")
_RX_UGML = re.compile(r"(\d+(?:\.\d+)?)\s*(?:µ|μ|u|micro)g\s*/\s*m?l")
_RX_UGML_RANGE = re.compile(r"(?i)(?:between\s+)?(\d+(?:\.\d+)?)\s*(?:(?:µ|μ|u|micro)g\s*/\s*m?l\s*)?"
                            r"(?:-|to|and)\s*(\d+(?:\.\d+)?)\s*(?:µ|μ|u|micro)g\s*/\s*m?l")
_RX_RTU = re.compile(r"(?i)\b(ready[- ]to[- ]use|\bRTU\b|pre-?diluted|undiluted|"
                     r"working\s+(?:solution|dilution)|neat)\b")
_RX_TITR = re.compile(r"(?i)\boptimal(?:ly)?\s+(?:concentrations?|dilutions?|titrated)|"
                      r"titrated\s+(?:in\s+house|for\s+each)|"
                      r"(?:concentrations?|dilutions?)\s+recommended\s+by\s+the\s+manufacturer|"
                      r"according\s+to\s+the\s+manufacturer'?s?\s+(?:recommendations?|instructions?)|"
                      r"manufacturer'?s?\s+recommended\s+(?:concentrations?|dilutions?)")
_RX_UL_IN = re.compile(r"(?i)(\d+(?:\.\d+)?)\s*(?:µ|μ|u|micro)l\b[^.]{0,40}?\bin\b\s*"
                       r"(\d+(?:\.\d+)?)\s*(?:µ|μ|u|micro)l")
_RX_UL_PER = re.compile(r"(?i)(\d+(?:\.\d+)?)\s*(?:µ|μ|u|micro)l\s*(?:/|per)\s*"
                        r"(test|well|sample|tube|reaction|million\s+cells|10\^?6\s*cells)")
# A-0089 section 2 item 1. An amount per test stated in MICROGRAMS had no field, so
# PMC9123179's "diluted to the working concentration of 0.2 µg per test" was counted as
# stating no dilution for all 16 of its primary antibodies. Amit ruled it a stated amount, in
# the same family as microlitres per test and micrograms per million cells, both of which
# already counted. The kit-fix note asked for `ul_per_test`, but microlitres per test already
# parse into `ul_per_volume`; the survey of unit codes found this gap instead.
#
# Both the MICRO SIGN and GREEK SMALL LETTER MU are accepted, because the corpus uses both.
# "per test" is required explicitly, so this cannot swallow µg/mL or µg per million cells.
_RX_UG_TEST = re.compile(
    r"(?i)(\d+(?:\.\d+)?)\s*(?:\u00b5g|\u03bcg|ug)\s*(?:/|per\s+)\s*test\b")
# A-0085 fix 3. A table that puts the unit in the column header leaves the cell a bare
# number, and a stated concentration read as not stated. PMC7946630 carries "0.8 (mg/ml)".
# mg/mL is a THOUSAND times µg/mL, so it gets its own field and is never coerced into ug_ml.
_RX_MGML = re.compile(r"(?i)(\d+(?:\.\d+)?)\s*\(?\s*mg\s*/\s*m\s*l\s*\)?")
_RX_UG_CELLS = re.compile(r"(?i)(\d+(?:\.\d+)?)\s*(?:µ|μ|u|micro)g\s*(?:/|per)\s*"
                          r"(?:1\s*)?(?:million|10\^?6|1e6)\s*cells")
_RX_MOLAR = re.compile(r"(?i)(\d+(?:\.\d+)?)\s*(n|µ|μ|u|micro|m|p)M\b")
_MOLAR_TO_NM = {"p": 0.001, "n": 1.0, "µ": 1000.0, "μ": 1000.0,
                "u": 1000.0, "micro": 1000.0, "m": 1e6}


_APP_WORDS = {
    "WB": r"western|immunoblot\w*|\bwb\b|\bib\b",
    "IHC": r"immunohisto\w*|\bihc\b",
    "IF": r"immunofluoresc\w*|\bif\b",
    "ICC": r"immunocyto\w*|\bicc\b",
    "FACS": r"flow|\bfacs\b|cytometr\w*",
}


def dilution_for_app(raw: Any, app: str | None) -> dict | None:
    """'1:1000 for Western blotting and 1:300 for immunofluorescence' on a WB row -> 1:1000.
    The parse of the one segment that names this application, else None. 2026-09-26."""
    if not app or app not in _APP_WORDS:
        return None
    txt = _clean(raw)
    segs = re.split(r";|,(?!\d{3})|\band\b|\bor\b|\)|\(", txt)
    hit = [sg for sg in segs if _RX_RATIO.search(sg) and re.search(_APP_WORDS[app], sg)]
    others = [sg for sg in segs if _RX_RATIO.search(sg) and any(
        re.search(w, sg) for k, w in _APP_WORDS.items() if k != app)]
    if len(hit) == 1 and others:
        return to_dilution(hit[0])
    return None


def dilution_for_target(raw: Any, target: Any) -> dict | None:
    """'1:1,000 for most antibodies except grp75 (1:3,000), actin (1:3,000)' -> 3000 on the
    grp75 row, 1000 on any row the exceptions do not name. 2026-09-26."""
    txt = _clean(raw)
    if len(set(_RX_RATIO.findall(txt))) < 2:
        return None
    t = _clean(target)
    if t and len(t) >= 2:
        m = re.search(re.escape(t) + r"[^:;]{0,25}?(1\s*[:/]\s*\d[\d,]*)", txt)
        if m:
            return to_dilution(m.group(1))
    m = re.search(r"(1\s*[:/]\s*\d[\d,]*)[^.;]{0,30}?\b(?:most|all|other|remaining|rest)\b|"
                  r"\b(?:most|all|other|remaining|rest)\b[^.;]{0,30}?(1\s*[:/]\s*\d[\d,]*)", txt)
    if m and re.search(r"\bexcept\b|\bunless\b|\bother than\b", txt):
        named = [x for x in re.findall(r"([a-z0-9][\w\-/ ]{1,25}?)\s*\(\s*1\s*[:/]", txt)]
        if t and any(t in n or n.strip() in t for n in named if len(n.strip()) >= 2):
            return None
        return to_dilution(m.group(1) or m.group(2))
    return None


def to_dilution(raw: Any) -> dict:
    """What the paper said about how much antibody, in whichever unit it chose.

    '1:200' → ratio 200. '2 µg/mL' → ug_ml 2.0. Never converts between them: without the
    stock concentration that conversion is a guess. Six further forms are recognised, added
    2026-09-22, each stored in its own field so nothing is coerced into a unit it is not.
    """
    txt = _clean(raw)
    out: dict[str, Any] = {k: None for k in _DIL_FIELDS}
    if not txt:
        return out
    ratios = [int(x.replace(",", "")) for x in _RX_RATIO.findall(txt)]
    # 2026-09-26: "1:000" and "1:00" are misprints, not dilutions of 0; and a stated range
    # or an unassigned pair ("1:250-1:1000", "1:1000, 1:500") is not one number. The first
    # case records nothing; the second goes to `ratio_range` and counts as specified.
    ratios = [r for r in ratios if r >= 2]
    if len(set(ratios)) >= 2:
        out["ratio_range"] = [min(ratios), max(ratios)]
        return out
    if ratios:
        out["ratio"] = ratios[0]
        return out
    m = _RX_UGML_RANGE.search(txt)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        if lo < hi:
            out["ug_ml_range"] = [lo, hi]
            return out
    m = _RX_UGML.search(txt)
    if m:
        out["ug_ml"] = float(m.group(1))
        return out
    m = _RX_UG_TEST.search(txt)
    if m:
        out["ug_per_test"] = float(m.group(1))
        return out
    m = _RX_MGML.search(txt)
    if m:
        out["mg_ml"] = float(m.group(1))
        return out
    m = _RX_UG_CELLS.search(txt)
    if m:
        out["ug_per_1e6_cells"] = float(m.group(1))
        return out
    m = _RX_UL_IN.search(txt)
    if m:
        out["ul_per_volume"] = {"ul": float(m.group(1)), "in_ul": float(m.group(2))}
        return out
    m = _RX_UL_PER.search(txt)
    if m:
        out["ul_per_volume"] = {"ul": float(m.group(1)), "per": m.group(2).lower()}
        return out
    m = _RX_MOLAR.search(txt)
    if m:
        out["molar_nm"] = float(m.group(1)) * _MOLAR_TO_NM[m.group(2).lower()]
        return out
    # The two verbal forms come last, so a number anywhere in the sentence wins over them.
    if _RX_TITR.search(txt):
        out["titrated_not_reported"] = True
        return out
    if _RX_RTU.search(txt):
        out["ready_to_use"] = True
    return out


# Which of the above count as the paper having SPECIFIED the amount. `titrated_not_reported`
# deliberately does not: it is the countable middle state between a number and silence.
_DIL_SPECIFIED = ("ratio", "ratio_range", "ug_ml", "ug_ml_range", "mg_ml", "ul_per_volume",
                  "ug_per_test", "ug_per_1e6_cells", "molar_nm", "ready_to_use")


def dilution_specified(d: Any) -> bool:
    if not isinstance(d, dict) or d.get("stated") is not True:
        return False
    if any(d.get(k) is not None for k in _DIL_SPECIFIED):
        return True
    # Author-stated alternatives ("1/400-1/500", "1:500 or 1:1000") specify the amount
    # when every branch does; the scalar is left empty so no branch is chosen. 2026-09-26.
    br = [b for b in (d.get("alternatives") or []) if isinstance(b, dict)]
    return len(br) >= 2 and all(any(b.get(k) is not None for k in _DIL_SPECIFIED) for b in br)


# ------------------------------------------------------------------ lab identity
# Latin letters that have NO Unicode canonical decomposition. NFKD leaves them intact, so
# the A-Za-z filter further down replaced them with a SPACE and split the name in two:
# "Claus Jorgensen" (with o-slash) became "rgensen c", "Soren Moller" became "ren m ller s".
# Worse than a refusal, because ingest.py then recorded `medium, from parsed` - the parser
# had no way to know it had failed. Found 2026-09-15 on the first paper of batch 1.
# Accented Latin (e-acute, u-umlaut, n-tilde) was always fine; it decomposes.
_TRANSLIT = {
    "\u00f8": "o", "\u00d8": "O",    # o/O with stroke      Danish, Norwegian
    "\u0142": "l", "\u0141": "L",    # l/L with stroke      Polish
    "\u0111": "d", "\u0110": "D",    # d/D with stroke      Croatian, Vietnamese
    "\u0127": "h", "\u0126": "H",    # h/H with stroke      Maltese
    "\u00e6": "ae", "\u00c6": "Ae",  # ae ligature          Danish, Norwegian, Icelandic
    "\u0153": "oe", "\u0152": "Oe",  # oe ligature          French
    "\u00df": "ss",                   # sharp s              German
    "\u00f0": "d", "\u00d0": "D",    # eth                  Icelandic
    "\u00fe": "th", "\u00de": "Th",  # thorn                Icelandic
    "\u0131": "i", "\u0130": "I",    # dotless/dotted i     Turkish
    "\u014b": "ng", "\u014a": "Ng",  # eng                  Sami
    "\u0167": "t", "\u0166": "T",    # t with stroke        Sami
    "\u0138": "k",                    # kra                  Greenlandic
}
_TRANSLIT_RE = re.compile("[" + "".join(_TRANSLIT) + "]")


def _translit(s: str) -> str:
    """Fold the non-decomposing Latin letters BEFORE NFKD sees them."""
    return _TRANSLIT_RE.sub(lambda m: _TRANSLIT[m.group(0)], s)


_PARTICLES = {"van", "von", "de", "del", "della", "der", "den", "di", "da", "dos", "la", "le"}


def norm_author(raw: Any) -> str:
    """Normalise a last-author string to 'surname i'. Accent-folded.

    Author strings arrive in BOTH conventions and they invert each other:
        "Maria J. Fernandez-Lopez"  (given ... surname)   -> fernandez-lopez m
        "Fernandez-Lopez MJ"        (surname initials)    -> fernandez-lopez m
        "Fernandez-Lopez, Maria J." (comma = surname first)-> fernandez-lopez m
    Getting this wrong silently merges or splits labs, and the lab IS the cluster
    variable for the ICC - so it is worth the special-casing.

    Surname particles stay attached: "van der Berg J" -> van der berg j.
    This is still only a proxy; see the plan for the cases it cannot solve
    (co-last authorship, consortium papers, PIs who move institution)."""
    txt = unicodedata.normalize("NFKD", _translit(str(raw or "")))
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    comma_first = "," in txt
    # Keep the ORIGINAL case and the periods: they are the only reliable way to tell an
    # initials block from a short surname (see is_initials below).
    cased = re.sub(r"[^A-Za-z.\s\-']", " ", txt).split()
    all_caps = not any(c.islower() for c in txt if c.isalpha())
    txt = re.sub(r"[^A-Za-z\s\-']", " ", txt).strip().lower()
    if not txt:
        return ""
    parts = txt.split()
    if len(parts) == 1:
        return parts[0]
    case_of = {}
    for i, c in enumerate(cased):
        if i < len(parts):
            case_of[i] = c

    def _join(tokens: list[str]) -> str:
        """Keep a leading particle run attached to the surname."""
        return " ".join(tokens)

    # Distinguishing "Fernandez-Lopez MJ" (initials) from "Bing Xia" (surname) CANNOT be
    # done on length. A length<=3 rule reads the surnames Xia, Wu, Xu, Li, Kim, Ng as
    # initials, so "Bing Xia" and "Bing Xu" BOTH normalise to "bing x" and two unrelated
    # labs merge into one cluster — silently, and disproportionately for East Asian names,
    # which are a large share of cancer-research last authors. Found 2026-09-14 on the
    # first two real papers ingested.
    #
    # Case and punctuation are the real signals: initials are written "MJ" or "M.J.",
    # surnames are written "Xia". When the whole string is upper-case the signal is gone,
    # so fall back to vowels ("MJ" has none, "LEE" does).
    VOWELS = set("aeiouy")

    def is_initials(i: int, tok: str) -> bool:
        if tok in _PARTICLES or "-" in tok:
            return False                       # particles and hyphenated names never are
        if len(tok) == 1:
            return True                        # "J"
        raw_tok = case_of.get(i, tok)
        if "." in raw_tok:
            return True                        # "M.J."
        if len(tok) > 3:
            return False
        if all_caps:
            return not (set(tok) & VOWELS)     # "MJ" yes, "LEE" no
        return raw_tok.isupper()               # "MJ" yes, "Xia" no

    if comma_first:
        # "Surname, Given M" / "van der Berg, Jan" -> surname precedes the comma.
        # parts were rebuilt after punctuation was stripped, so re-split the original.
        head = re.sub(r"[^A-Za-z\s\-']", " ",
                      "".join(c for c in unicodedata.normalize("NFKD", str(raw))
                              if not unicodedata.combining(c)).split(",")[0]).strip().lower().split()
        tail = [p for p in parts if p not in head]
        if head:
            return f"{' '.join(head)} {tail[0][0] if tail else ''}".strip()

    first_init = is_initials(0, parts[0])
    last_init = is_initials(len(parts) - 1, parts[-1])
    if last_init and not first_init:
        surname_tokens, initial = parts[:-1], parts[-1][0]
    elif first_init and not last_init:
        # strip EVERY leading initials token, not just one: "M. J. Fernandez-Lopez"
        n = 0
        while n < len(parts) - 1 and is_initials(n, parts[n]):
            n += 1
        surname_tokens, initial = parts[n:], parts[0][0]
    else:
        # "Given [Middle] Surname" - the common full-name case
        idx = next((i for i, p in enumerate(parts) if p in _PARTICLES), None)
        if idx is not None and idx < len(parts) - 1:
            surname_tokens, initial = parts[idx:], parts[0][0]
        else:
            surname_tokens, initial = [parts[-1]], parts[0][0]

    # drop a particle that ended up leading a single-token surname by accident
    surname = _join(surname_tokens).strip()
    return f"{surname} {initial}".strip()


def author_ambiguous(raw: Any) -> bool:
    """True when the given/surname split genuinely cannot be decided from the string.

    "Maria-Jose Garcia Ruiz" is either given=Maria-Jose surname=Garcia Ruiz (Spanish double
    surname) or given=Maria-Jose Garcia surname=Ruiz. No rule settles it, and guessing
    wrong splits one lab into two clusters — which is the one error the ICC cannot survive.
    norm_author takes the last token and this flag says "make the operator confirm".
    ORCID, when present, makes the whole question moot."""
    txt = unicodedata.normalize("NFKD", _translit(str(raw or "")))
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    if "," in txt:
        return False
    parts = re.sub(r"[^A-Za-z\s\-']", " ", txt).strip().lower().split()
    if len(parts) < 3:
        return False
    if any(p in _PARTICLES for p in parts):
        return False                      # a particle marks where the surname starts
    return not any(len(p) <= 2 for p in parts)   # an initial would disambiguate it


# Words that describe a SUBUNIT of an institution rather than naming one. Stripping them is
# right; the bug was what came after. "Department of Biochemistry, University of Sussex"
# became " of biochemistry  of sussex", whose first word is "of", so every ORCID-less author
# at any "Department of ..." was given the lab_id "<surname>|of" and collided with every
# other one. Found 2026-09-17 on two unrelated papers in the same batch.
_AFF_NOISE = re.compile(r"\b(department|dept|division|school|faculty|institute|institut|"
                        r"laboratory|lab|centre|center|unit|section|programme|program|"
                        r"of|the|and|for|at|in|de|del|des|der|und)\b")


def norm_affiliation(raw: Any) -> str:
    txt = _clean(raw)
    txt = _AFF_NOISE.sub(" ", txt)
    txt = re.sub(r"[^a-z0-9\s]", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def lab_id(last_author: Any, affiliation: Any = None, orcid: Any = None) -> str:
    """ORCID wins when present — it is the only stable identifier here."""
    if orcid and str(orcid).strip():
        return f"orcid:{str(orcid).strip()}"
    a = norm_author(last_author)
    aff = norm_affiliation(affiliation)
    # Two tokens, not one. A single token is too coarse once the stopwords are gone
    # ("medicine", "biochemistry" and "oncology" are each shared by hundreds of labs), and
    # it was the single-token rule that let "of" stand in for an entire institution.
    tok = "-".join(aff.split()[:2]) if aff else ""
    return f"{a}|{tok}".strip("|")


def norm_target(raw: Any) -> str:
    """Loose antigen normalisation for grouping: 'Ki-67'/'Ki67'/'MKI67' → 'ki67'.
    Deliberately conservative — it groups spelling variants, it does not resolve synonyms
    to gene symbols (that needs a real ontology and is out of scope)."""
    txt = _clean(raw)
    txt = re.sub(r"\b(anti|antibody|ab)\b", " ", txt)
    txt = re.sub(r"[^a-z0-9]", "", txt)
    return txt


# ------------------------------------------------------------------ coverage
# v13: `stimulation` is RECORDED but not scored, on the same footing as `companion_stains`.
#
# It is the step before intracellular cytokine staining - PMA and ionomycin, a peptide pool,
# anti-CD3/CD28, plus the secretion block - and 7 of the 20 immunology wave-1 papers report it
# in full while the schema kept none of it. It is not in COVERAGE_SLOTS because its
# applicability rule is not settled: it exists for an ICS protocol and for nothing else, and
# adding it to the denominator would charge every western blot in the corpus for omitting a
# step it cannot have. Record it now, so the data exists; score it once Amit has said which
# protocols must have it.
RECORDED_NOT_SCORED = ["stimulation"]

COVERAGE_SLOTS = ["fixation", "retrieval", "permeabilization", "blocking",
                  "primary_incubation", "secondary_incubation", "washes", "detection"]

# `enrichment` is RECORDED from v15 but not yet SCORED, and the reason is a rule this
# project has kept from the start: a slot may not be asserted for a paper nobody asked the
# question of. The 637 papers already read were read under prompts that had no enrichment
# question, so back-filling `stated: false` onto them would put 637 claims in the corpus
# that no reader ever made. Adding it to COVERAGE_SLOTS invalidated every record the moment
# it was tried, which is the validator doing its job.
#
# It becomes a scored slot when a single-slot back-fill pass has asked the question of the
# existing corpus, the way the wash list and the staining buffer were done. Until then it is
# reported descriptively, on the papers that carry it.

# v15, 2026-09-22 (B3). Rami asked which of the unrecorded steps are frequent enough to
# earn a slot. Bead or magnetic enrichment is named in 119 papers and a dissociation enzyme
# in 108; decalcification (4), tissue clearing (16) and aldehyde quench (8) are not, and go
# in the discussion as absences instead. Enrichment earns one because it decides which cells
# the panel can see at all: a CD8 stain on a bead-purified CD8 population and the same stain
# on a whole dissociate are not the same experiment, and the paper that omits the enrichment
# has withheld the thing that determines what the numbers mean.
#
# It is CONDITIONAL, on the same terms as antigen retrieval: only a preparation that could
# have been enriched is scored against it. A paraffin section cannot be.
ENRICHABLE_PREPS = {"cell_suspension", "whole_blood", "cultured_cells", "organoid"}


# Fields that make a slot USEFUL. `stated: true` alone is not enough: a real record
# arrived with detection {"stated": true, "value": null, "raw": "HRP-conjugated secondary
# antibodies and ECL"} — true in the sense that the paper mentioned detection, but nothing
# analysable came out of it. Counting that as coverage overstates exactly the number the
# corpus exists to report.
# 2026-09-26: a stated range ("2-3 h", "5-10%") is a specified parameter; it lives in a
# *_range field so no single value is asserted, and counts here like the scalar would.
_PAYLOAD = {
    "fixation": ("agent", "percent", "percent_range", "time_min", "time_min_range", "temp_c"),
    "retrieval": ("method", "buffer", "ph", "time_min", "time_min_range", "temp_c"),
    "permeabilization": ("agent", "percent", "percent_range", "time_min", "time_min_range"),
    "blocking": ("agent", "percent", "percent_range", "time_min", "time_min_range", "serum_host"),
    "primary_incubation": ("time_min", "time_min_range", "temp_c"),
    "secondary_incubation": ("time_min", "time_min_range", "temp_c"),
    "washes": ("buffer", "repeats", "time_min", "time_min_range"),
    "detection": ("value",),
    "stimulation": ("agent", "concentration", "time_min"),
    "enrichment": ("method", "target", "kit"),
}


# --------------------------------------------------------- repeated steps (v13/v14)
# A slot may hold a LIST when the protocol performs that step more than once: a phospho-flow
# run fixes, stains, refixes and repermeabilises, and a flow panel may state a tetramer
# incubation, a surface incubation and an intracellular incubation at three temperatures.
#
# This was very nearly a silent disaster. v13 allowed the lists in the prompt and in ingest
# but not here, so `slot_stated` received a list, failed its `isinstance(d, dict)` test and
# returned False - a protocol that described its fixation TWICE scored as not describing it
# at all. Found 2026-09-20 while adding the v14 incubation lists.
#
# Semantics, and they differ between the two readings on purpose:
#   stated         - ANY entry describes the step. The step happened and the paper says so.
#   parameterised  - EVERY described entry carries a parameter. A protocol that gives the
#                    conditions of its first fixation and nothing about its refix has not
#                    specified its fixation, and the strict reading is where that shows.
def _entries(d: Any) -> list:
    return [x for x in (d if isinstance(d, list) else [d]) if isinstance(x, dict)]


def _slot_stated_one(slot, d) -> bool:
    """Is the step described at all, whatever detail it carries?

    This is the COVERED half of Rami's ruling of 2026-09-18: a step the authors describe
    without naming its reagent or any parameter - "samples were fixed", "following washing",
    "blocked, then incubated with primary antibody" - is covered. They told the reader the
    step happened. What they withheld is the detail, and that is counted separately rather
    than folded into the same number. The ruling applies to every slot, not just to values
    handed to a manufacturer.

    One exception, and it is not about detail: a peroxidase QUENCH does not satisfy the
    blocking slot. It stops endogenous peroxidase; it does not set the background against
    which a signal is judged, which is what the blocking slot measures. A paper describing
    only "3% H2O2" has not described its block at any level of detail. Rami's ruling,
    2026-09-16.
    """
    if not isinstance(d, dict) or not d.get("stated"):
        return False
    if slot == "blocking" and d.get("agent") == "peroxidase_quench":
        return False
    return True


def _slot_parameterised_one(slot, d) -> bool:
    """Stated AND carrying at least one analysable field.

    The COUNTABLE half of the same ruling, and the stricter of the two readings. A real
    record arrived with detection {"stated": true, "value": null, "raw": "HRP-conjugated
    secondary antibodies and ECL"} - true in the sense that the paper mentioned detection,
    but nothing analysable came out of it. Someone trying to repeat the experiment gets a
    step name and no instructions.

    Neither number is the truth on its own. The covered figure is the best case for the
    literature, this one is the worst, and the gap between them is itself a finding: it is
    the share of steps that are named but not specified.
    """
    if not slot_stated(slot, d):
        return False
    keys = _PAYLOAD.get(slot)
    if not keys:
        return True
    if any(d.get(k) is not None for k in keys):
        return True
    # v15 (B9): "on ice" is a stated temperature even though it is not a number.
    if "temp_c" in keys and d.get("temp_on_ice") is True:
        return True
    # 2026-09-21, Rami's ruling. An author who writes "2 h at RT or overnight at 4 C" HAS
    # specified the step: a replicator can read that and proceed, which is the whole thing
    # this measure is about. What they have not done is pick one, and the corpus must not
    # pick for them - it used to, by accident, because duration and temperature were each
    # derived by a separate regex over the whole excerpt and the two landed in different
    # branches (960 minutes at 20 C, a condition no paper describes). Those records now
    # carry the branches under `alternatives` with the scalars cleared, so the scalar test
    # above fails on them. This clause is what keeps them counted as specified.
    #
    # The bar is the same one the scalars face, applied to every branch: a choice between
    # two conditions is specified only if BOTH conditions are. "overnight at 4 C or as
    # convenient" is not.
    branches = [b for b in (d.get("alternatives") or []) if isinstance(b, dict)]
    if len(branches) >= 2 and all(any(b.get(k) is not None for k in keys) for b in branches):
        return True
    return False


# (the old name `slot_usable` is aliased at the end of this module, after the
# list-aware wrappers are defined)


# The token field of each slot: the one whose value can come back as the catch-all "other".
_TOKEN_FIELD = {"fixation": "agent", "retrieval": "method", "permeabilization": "agent",
                "blocking": "agent", "washes": "buffer", "detection": "value"}


def _slot_unmapped_only_one(slot, d) -> bool:
    """Stated, and the ONLY thing in it is the catch-all token `other`.

    Found 2026-09-18, on the first wave read after the covered/specified split. Six of the
    eight slots came back with ZERO bare steps, which is not plausible: "cells were fixed"
    and "After incubation, cells were washed" are in the corpus and specify nothing. What
    happens is that a reader leaves the token field out rather than writing an explicit
    null, `_fill` maps the raw text to a token, and any raw it cannot recognise becomes
    `other` - so a sentence with no reagent in it arrives carrying a value and counts as
    specified. `_fill` already refuses to overwrite a DELIBERATE null; it has no way to know
    that an absent key meant the same thing.

    `other` is not always empty, which is why this is a third state and not a correction:
    "NcmECL Ultra Reagent" and "Cell Staining Buffer" are real named reagents that the
    vocabulary simply does not carry, and they belong with the specified. So a slot counts
    as unmapped-only when `other` is ALL it has - no percent, no time, no temperature, no
    repeats. Those are the ones that are really bare, plus the handful whose reagent is
    genuinely unknown to the vocabulary, and both want a human rather than a silent 1.
    """
    if not slot_stated(slot, d):
        return False
    tf = _TOKEN_FIELD.get(slot)
    if not tf or d.get(tf) != "other":
        return False
    return not any(d.get(k) is not None for k in _PAYLOAD.get(slot, ()) if k != tf)


def slot_bare(slot: str, d: Any) -> bool:
    """Described, but with nothing analysable in it. The countable category itself.

    A slot whose only content is the catch-all `other` token counts here too: see
    `slot_unmapped_only` for why an absent token field silently became a present one."""
    return slot_stated(slot, d) and (not slot_parameterised(slot, d)
                                     or slot_unmapped_only(slot, d))


# MeSH terms that mark a paper as cancer research. Substring match, case-folded, against
# the terms recorded at extraction — no network call here, so the gate is reproducible and
# auditable from the stored record alone.
#
# Why MeSH and not keywords: the first out-of-domain paper to reach the corpus was
# "The tumor suppressor PTEN and the PDK1 kinase regulate formation of the columnar neural
# epithelium" (eLife 2016, 10.7554/eLife.12034) — a developmental-biology paper on mouse
# neural plate. Its TITLE says "tumor suppressor", its author keywords say "tumor
# suppressor" and "stem cells", and its affiliation is Memorial Sloan Kettering CANCER
# Center. Every keyword screen passes it. Its MeSH terms contain no neoplasm term at all.
CANCER_MESH = (
    "neoplas",          # Neoplasms and the whole C04 tree; also "Drug Resistance, Neoplasm"
    "carcinom", "sarcom", "lymphom", "leukemi", "leukaem", "melanom", "glioma",
    "glioblastom", "myelom", "adenom", "blastoma", "tumor virus", "oncogen",
    "antineoplastic", "cell line, tumor", "carcinogen", "metastas",
)


def cancer_mesh_hits(mesh_terms) -> list[str]:
    """Which recorded MeSH terms mark this as cancer research. Empty list = none."""
    out = []
    for t in (mesh_terms or []):
        low = str(t).lower()
        if any(k in low for k in CANCER_MESH):
            out.append(t)
    return out


def domain_status(mesh_terms, hits) -> str:
    """confirmed | needs_check | unscreened.

    `needs_check`, not `excluded`: no neoplasm MeSH term is STRONG evidence a paper is out
    of domain, but it is not proof. Known ways a real cancer paper lands here —
      * the work is basic cell biology done in a tumour line, indexed under "HeLa Cells"
        rather than a neoplasm term (arguably out of domain anyway, which is the point of
        looking);
      * an indexer chose organ/pathway headings over a neoplasm heading;
      * the paper is indexed but sparsely, as short formats sometimes are.
    So it is marked for a human, not thrown away. `unscreened` is different and must not be
    conflated: it means nobody looked, usually because MeSH indexing lags publication by
    months and a recent paper has no terms at all yet."""
    if not mesh_terms:
        return "unscreened"
    return "confirmed" if hits else "needs_check"


# ------------------------------------------------------- domain review queue
REVIEW_HEADER = ["doi", "verdict", "title", "journal", "year", "mesh_terms", "note"]


def read_domain_verdicts(path: str) -> dict[str, str]:
    """{doi: verdict} from the review CSV. Blank verdict = still pending."""
    import csv as _csv
    if not os.path.exists(path):
        return {}
    out = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in _csv.DictReader(f):
            doi = (row.get("doi") or "").strip().lower()
            if doi:
                out[doi] = (row.get("verdict") or "").strip().lower()
    return out


# ------------------------------------------------------- MDAR compliance (AXIS A)
# Verbatim requirements from the MDAR Checklist for Authors, read 2026-09-14
# (framework: PNAS 2021, doi:10.1073/pnas.2103238118). These are an EXTERNAL standard —
# quote them, do not paraphrase them, and do not add to them. Anything we think a paper
# should report that is NOT on this list belongs on the reproducibility axis instead.
MDAR_ITEMS = {
    "antibodies": "For commercial reagents, provide supplier name, catalogue number and "
                  "RRID, if available.",
    "cell_lines": "Cell lines: Provide species information, strain. Provide accession "
                  "number in repository OR supplier name, catalog number, clone number, "
                  "OR RRID.",
    "animals": "Laboratory animals or Model organisms: Provide species, strain, sex, age, "
               "genetic modification status.",
    "protocol_citation": "Provide DOI OR other citation details if detailed step-by-step "
                         "protocols are available.",
    "replicates": "State number of times the experiment was replicated in laboratory. "
                  "Define whether data describe technical or biological replicates.",
}


# Rami's ruling, 2026-09-22 (D2). Vendor plus clone counts as identifying an antibody, as
# `partial`, reported separately from the strict MDAR item rather than folded into it.
#
# Why it is `partial` and not `full`, which was the question Rami asked. A clone name is a
# hybridoma, so it fixes the binding molecule: clone 53-6.7 anti-CD8a is the same
# immunoglobulin whoever sells it. What it does not fix is the catalogue item, because one
# vendor sells one clone as a dozen products differing by conjugate, vial size and
# formulation, each with its own catalogue number. Add the conjugate and you reach one
# product, or very nearly, in almost every real case. Hence three levels, not two.
#
# What it is worth: strict identification of commercial primaries is 84.0% in the cancer arm
# and 53.9% in immunology, a 30-point gap. Counting vendor+clone it is 90.3% and 78.9%, an
# 11-point gap. Two thirds of the apparent difference between the two fields was the two
# fields naming their reagents differently, not reporting them differently.
def antibody_identification_level(a: dict) -> str:
    """How close the paper's own words come to naming ONE antibody.

    Ordered by resolving power, strongest first. Rami corrected this ladder on 2026-09-22,
    and the correction is about what each identifier actually guarantees:

      rrid                   An RRID is globally unique, resolves on its own without a
                             vendor, and survives the vendor renaming or retiring the
                             product. It is the only identifier here that is stable over
                             time. The catalogue number it maps to is inside the registry
                             record, so RRID alone is enough.
      vendor_catalogue       Resolves to one product TODAY. Weaker than an RRID because a
                             catalogue number can be reassigned or discontinued, and because
                             it only works with the vendor attached.
      catalogue_only         A number with no vendor. Numbering schemes overlap between
                             companies, so this does not resolve. Rare: 44 rows in the
                             cancer arm, 3 in immunology.
      vendor_clone_conjugate A clone is a hybridoma, so it fixes the BINDING MOLECULE but
      vendor_clone           not the purchasable item: one vendor sells one clone as a dozen
                             products differing by conjugate, size and formulation. Adding
                             the conjugate narrows it to one product or nearly. Recorded
                             because the literature uses it constantly (25% of immunology
                             primaries have no catalogue and no RRID but do have both), and
                             kept below the two above because it does not name one antibody.
      none
    """
    def has(k):
        v = a.get(k)
        return v not in (None, "", "not_stated")
    if has("rrid"):
        return "rrid"
    if has("vendor") and has("catalogue"):
        return "vendor_catalogue"
    if has("vendor") and has("clone"):
        return "vendor_clone_conjugate" if has("conjugate") else "vendor_clone"
    if has("catalogue"):
        return "catalogue_only"
    return "none"


# The levels that name ONE antibody. `catalogue_only` and the two clone levels do not.
_RESOLVES = ("rrid", "vendor_catalogue")


def mdar_compliance(rec: dict) -> dict[str, str]:
    """Per MDAR item: met | partial | not_met | na.

    `na` is load-bearing — a paper that used no animals is not failing the animal item, and
    counting it as a failure would inflate every number here. Report met/(met+partial+
    not_met) and never divide by the full paper count."""
    out = {}
    mats = rec.get("materials") or {}

    # MDAR's antibody item is about COMMERCIAL reagents, and the scoring used to be an
    # all() over every primary carrying a truthy `vendor`. That inverted the result on the
    # best-reported papers: PMC11423277 lists 52 antibodies with BOTH a catalogue number
    # and an RRID plus one gift antibody whose provenance was recorded in `vendor`, and
    # that single row scored the paper not_met. Found 2026-09-16.
    #
    # A paper whose commercial antibodies are not all identified the same way is now
    # `review`, not a verdict. Rami's call: "if a paper has a combination, mark for review
    # without deciding — in most such cases it is a custom antibody that isn't registered,
    # and I would anyway want to know how many there are." `review` is excluded from the
    # compliance denominator exactly like `na`, and every case is listed in
    # research_corpus/derived/antibody_mdar_review.csv.
    # Scored on COMMERCIAL primaries only, which is what the MDAR item asks about. A gift or
    # an in-house antibody has no catalogue number in existence, so counting it as a
    # commercial failure is simply wrong; both are reported separately instead.
    #
    # Rami's rule, 2026-09-17: "if a paper has cat and RRID for some and not for others, but
    # the others have a vendor, that means the cats and RRIDs are MISSING and I would like to
    # know and report as partial. If antibodies have cat/rrid and one or two don't and also
    # don't have a vendor, they are probably gifts and I need to review."
    #
    # So a commercial antibody without a catalogue is a reporting failure and scores, while
    # an antibody whose origin cannot be determined at all sends the paper to `review`.
    # v13: the MDAR item is explicitly about ANTIBODIES, so a viability dye or a tetramer in
    # the same panel must not enter its denominator. Derived, not filtered by the caller.
    prim = [a for a in antibodies_only(rec.get("antibodies"))
            if a.get("role") == "primary"]
    prov = {id(a): antibody_provenance(a) for a in prim}
    comm = [a for a in prim if prov[id(a)] == "commercial"]
    unknown = [a for a in prim if prov[id(a)] == "unstated"]
    if not prim:
        out["antibodies"] = "na"          # no primary antibodies at all; nothing to score
    elif not comm and unknown and len(unknown) == len(prim):
        # The hole this closes, found 2026-09-16 on PMC7919093 and PMC11803395: a paper that
        # names NO origin for ANY primary has no commercial antibodies by the classifier, so
        # it used to score `na` and drop out of the compliance denominator entirely. That
        # exempts precisely the most flagrant failures — seven primaries with no vendor, no
        # catalogue and no RRID between them scored the same as a paper that used no
        # antibodies. It also never reached antibody_mdar_review.csv, because flags.py lists
        # only `review`. These are almost certainly ordinary commercial reagents reported
        # with nothing attached, but the classifier cannot prove it, so this does not decide:
        # it sends them to review, which is Rami's rule for an origin that cannot be
        # determined. They now appear on the review list instead of vanishing.
        out["antibodies"] = "review"
    elif not comm:
        out["antibodies"] = "na"          # gifts / in-house only; the item asks about commercial
    else:
        full = [a for a in comm if a.get("catalogue") and a.get("rrid")]
        cat = [a for a in comm if a.get("catalogue")]
        if len(full) == len(comm):
            out["antibodies"] = "met"
        elif cat:
            # Some or all commercial primaries are short of a catalogue or an RRID. Both are
            # the same kind of miss, and MDAR softens the RRID with "if available".
            out["antibodies"] = "partial"
        else:
            out["antibodies"] = "not_met"   # no commercial primary identified at all
        # An antibody with NO origin stated cannot be scored: it is either a gift with
        # nothing to register or an omission. Not the pipeline's call.
        #
        # This used to require `full or cat` - at least one identified antibody alongside.
        # That silently exempted the papers that identify NOTHING, which is exactly where an
        # unstated origin most needs a human look: on a paper with no catalogue numbers at
        # all you cannot tell an unregistered gift from a wholesale omission. Found
        # 2026-09-17 on PMC11184876, which has 4 unstated-provenance antibodies and never
        # reached the review list.
        if unknown:
            out["antibodies"] = "review"

        # The lenient reading, kept as its OWN item so the strict MDAR number above is
        # untouched and both can be published side by side (Rami, 2026-09-22).
        # Three rungs, because the strict MDAR item conflates two very different misses.
        #   antibodies             catalogue AND RRID on every commercial primary (MDAR)
        #   antibodies_cat_or_rrid either one of them            (the practical standard)
        #   antibodies_incl_clone  or vendor + clone             (Rami, 2026-09-22)
        # Three items beside the strict MDAR one, so all four can be published together.
        #   antibodies             catalogue AND RRID on every commercial primary (MDAR)
        #   antibodies_resolvable  an RRID, or a vendor with a catalogue: names ONE product
        #   antibodies_incl_clone  or vendor + clone: names the binder, not the product
        lvl = [antibody_identification_level(a) for a in comm]
        out["antibodies_resolvable"] = (
            "met" if all(x in _RESOLVES for x in lvl)
            else "partial" if any(x in _RESOLVES for x in lvl)
            else "not_met")
        out["antibodies_incl_clone"] = (
            "met" if all(x != "none" for x in lvl)
            else "partial" if any(x != "none" for x in lvl)
            else "not_met")

    cls = mats.get("cell_lines") or []
    # A-0085 fix 2. `primary_cultures` was never read here, so a paper whose cell materials
    # are primary cultures scored this item `na` - excluded from the denominator - rather
    # than on what it actually reported. 50 of the 202 records carry such entries. An
    # immortalised line and a primary culture are not judged alike: a line is identified by
    # an RRID, an accession or a vendor catalogue, and a primary culture has none of those
    # because it is not catalogued, so it is scored on whether the paper states WHERE the
    # culture came from, per the fix note of 2026-11-26. A paper carrying both kinds is
    # judged on both.
    pcs = mats.get("primary_cultures") or []
    if not cls and not pcs:
        out["cell_lines"] = "na"
    else:
        def cl_ok(c):
            ident = c.get("rrid") or c.get("accession") or (c.get("source") and c.get("catalogue"))
            return bool(c.get("species")) and bool(ident)

        def pc_ok(c):
            return bool(c.get("source"))
        oks = [cl_ok(c) for c in cls] + [pc_ok(c) for c in pcs]
        out["cell_lines"] = ("met" if all(oks)
                             else "partial" if any(oks) else "not_met")

    ans = mats.get("animals") or []
    if not ans:
        out["animals"] = "na"
    else:
        need = ("species", "strain", "sex", "age")
        full = [a for a in ans if all(a.get(k) for k in need)]
        out["animals"] = ("met" if len(full) == len(ans)
                          else "partial" if any(a.get("species") for a in ans) else "not_met")

    # THREE classes, settled 2026-09-16 by Rami. MDAR asks for "DOI OR other citation
    # details if detailed step-by-step protocols are available", which is ambiguous enough
    # that a bare "performed as previously described (25)" could be scored either way - and
    # scoring it `met` would make the item meaningless, since nearly every Methods section
    # cites something. So:
    #   protocol_resource  -> met      a real protocol (protocols.io, Bio-protocol,
    #                                  Nature Protocols, STAR Protocols, a protocol DOI)
    #   paper_reference    -> partial  points at another PAPER. Whether a step-by-step
    #                                  protocol actually lives there, and whether it is any
    #                                  good, is a human judgement. Every one is written to
    #                                  derived/protocol_citations.csv for review.
    #   nothing            -> not_met
    pc = mats.get("protocol_citation") or {}
    kind = protocol_citation_kind(pc)
    out["protocol_citation"] = {"protocol_resource": "met",
                                "paper_reference": "partial"}.get(kind, "not_met")

    rp = mats.get("replicates") or {}
    if rp.get("stated") and rp.get("n") and rp.get("type"):
        out["replicates"] = "met"
    elif rp.get("stated"):
        out["replicates"] = "partial"
    else:
        out["replicates"] = "not_met"
    return out


# WHERE THE ANTIBODY CAME FROM. Added 2026-09-17 because `vendor` was doing two jobs at
# once: it held "BioLegend" and it held "kindly provided by M. Conrad", and MDAR's antibody
# item is explicitly about COMMERCIAL reagents. Conflating them meant a gift antibody with
# no catalogue number to give was scored as a commercial one that failed to give it.
#
# Across the first 34 papers, 62 primaries had a vendor but no catalogue. Fifty-six were
# ordinary suppliers - BioLegend, Abcam, Cell Signaling, Santa Cruz, BD - which is a real
# reporting failure and must be counted as one. Four were academic gifts, which is not a
# failure at all: there is no catalogue number in existence.
#
# The reader states `provenance` directly from v7 on. This classifier is the backstop for
# records written before that, and for a reader who leaves it out.
_GIFT = re.compile(r"(?i)kindly|\bgift\b|gifted|generously|graciously|provided by|"
                   r"courtesy of|obtained from (?:dr|prof)\b|\bdr\.?\s+[a-z]|"
                   r"\bprof\.?\s+[a-z]")
_ACADEMIC = re.compile(r"(?i)universit|institute?\b|hospital|cancer cent|school of medicine|"
                       r"academy of|college\b|\bcnio\b|\bnih\b|laborator(?:y|ies) of")
_COMPANY = re.compile(r"(?i)\b(inc|ltd|llc|gmbh|corp|corporation|co|ag|sa|bv|plc|"
                      r"biotech\w*|technologies|systems|biosciences?|bioscience|"
                      r"laboratories|labs?|pharma\w*|diagnostics|reagents?)\b\.?")
_IN_HOUSE = re.compile(r"(?i)in.?house|home.?made|our (?:lab|group|institute)|"
                       r"generated (?:in|by) (?:our|the authors|this)|raised in our|"
                       r"produced (?:in|by) (?:our|this)|self.made")


def antibody_provenance(ab) -> str:
    """commercial | gift | in_house | unstated — who the antibody came from.

    MDAR's antibody item asks for supplier, catalogue number and RRID "for commercial
    reagents". A gift or an in-house antibody has no catalogue number to give, so scoring it
    as a commercial failure is wrong; and an in-house antibody is a reproducibility problem
    of a different and arguably worse kind, since nobody outside the lab can obtain it at
    all. Both need counting, neither belongs in the commercial denominator."""
    if not isinstance(ab, dict):
        return "unstated"
    explicit = str(ab.get("provenance") or "").strip().lower()
    if explicit in ("commercial", "gift", "in_house", "unstated"):
        return explicit
    v = str(ab.get("vendor") or "").strip()
    if not v:
        return "unstated"
    if _IN_HOUSE.search(v):
        return "in_house"
    if _GIFT.search(v):
        return "gift"
    # A university or institute with no company suffix is a person's laboratory, not a
    # supplier. DSHB and ATCC are non-profit SUPPLIERS and do carry catalogue numbers, so
    # the company test has to run first for them - they carry no academic cue either.
    if _ACADEMIC.search(v) and not _COMPANY.search(v):
        return "gift"
    return "commercial"


PROTOCOL_RESOURCE = re.compile(
    r"(?i)protocols?\.io|bio-?protocol|nature protocols|star protocols|jove|"
    r"journal of visualized experiments|springer protocols|current protocols|"
    r"10\.17504|protocol exchange|"
    # A-0085 fix 7, the four abbreviations named in A-0088 item 1, matched with and without
    # their full stops. Spelled-out "nature protocols" and "current protocols" were already
    # here; the abbreviated forms were not, so an abbreviated citation to a protocol journal
    # was classed paper_reference.
    r"nat\.?\s*protoc\.?|methods\s+mol\.?\s*biol\.?|"
    r"j\.?\s*vis\.?\s*exp\.?|curr\.?\s*protoc\.?\s*immunol\.?")


def protocol_citation_kind(pc):
    """protocol_resource | paper_reference | none - see mdar_compliance for why three.

    `protocol_resource` is a citation to something that IS a protocol. `paper_reference`
    is a pointer to another paper ("as previously described (25)"), which may or may not
    contain a usable protocol; that call belongs to a person, not to this function."""
    if not isinstance(pc, dict) or not pc.get("stated"):
        return "none"
    explicit = str(pc.get("kind") or "").strip().lower()
    # `supplied_here`: the paper publishes its OWN full protocol as supplementary material.
    # That is strictly better than citing someone else's, and under the three-class rule it
    # was the only case that scored as an absence. Rami's ruling, 2026-09-16.
    if explicit in ("protocol_resource", "paper_reference", "supplied_here", "none"):
        return explicit
    blob = " ".join(str(pc.get(k) or "") for k in
                    ("doi", "citation", "raw", "reference", "source_sentence"))
    if PROTOCOL_RESOURCE.search(blob):
        return "protocol_resource"
    return "paper_reference" if blob.strip() else "none"


# `tissue_section_unspecified` (ruling 9) belongs here: it IS a section, so it has a
# retrieval slot and a thickness slot, which is exactly what the stratum is for.
# 2026-09-26. `frozen_fresh` was being assigned whenever the prep sentence said "OCT" or
# "snap-frozen", even when the tissue had been perfusion-fixed and post-fixed in the
# sentence before - the mapper sees only the quoted prep sentence. Readers in every
# neuroscience wave logged it; it misfiles the stain as unfixed, which is the one fact the
# token exists to carry. Evidence of fixation BEFORE freezing (perfusion, post-fix,
# sucrose cryoprotection, immersion fixation) anywhere in the application's prep or
# fixation text now settles it as `frozen_fixed`, unless the prep sentence itself says the
# tissue was fresh or unfixed. Fixation of sections AFTER cutting ("sections were fixed in
# acetone") carries none of those words, so fresh-frozen sections fixed on the slide stay
# `frozen_fresh`.
_PRE_FREEZE_FIX = re.compile(r"perfus\w*|post-?fix\w*|cryoprotect\w*|sucrose|immersion[- ]fix\w*|"
                             r"drop[- ]fix\w*")
_FRESH_CUE = re.compile(r"unfixed|non-?fixed|without fixation|fresh(?:ly)?[- ]frozen|"
                        r"fresh[- ]snap")


def settle_frozen(pt: dict, application: dict) -> str | None:
    val = pt.get("value")
    if val != "frozen_fresh":
        return val
    raw = _clean(pt.get("raw"))
    if _FRESH_CUE.search(raw):
        return val
    texts = [raw]
    fx = application.get("fixation")
    for d in (fx if isinstance(fx, list) else [fx]):
        if isinstance(d, dict) and d.get("stated"):
            texts.append(_clean(d.get("raw")))
    return "frozen_fixed" if any(_PRE_FREEZE_FIX.search(t) for t in texts) else val


TISSUE_PREPS = {"ffpe", "frozen_fixed", "frozen_fresh", "whole_mount",
                "tissue_section_unspecified",
                # v15: both are sectioned tissue, so both have a retrieval step and a
                # thickness to report, whoever cut them.
                "tissue_microarray", "archival_clinical"}

# Preparations with no section and no dewaxing step, so structurally no antigen retrieval
# and no thickness. `cell_suspension` joins `cultured_cells` here, not in TISSUE_PREPS,
# even though the cells came out of a tumour: the stratum is not about provenance, it is
# about which slots the technique HAS. A dissociated tumour is stained in a tube exactly
# like a cultured line, and contributes zero rows to the retrieval and section-thickness
# claims either way. Putting it in TISSUE_PREPS would add a retrieval denominator that can
# never have a numerator, which is the arithmetic error `applicable_slots` exists to stop.
# `organoid` and `tissue_lysate` joined on 2026-09-16 for the same reason: a 3D culture
# and a tumour homogenate are no more sectioned or dewaxed than a cultured line is.
# Reversible in one line if the strata are ever redefined by provenance.
SUSPENSION_PREPS = {"cultured_cells", "cell_suspension", "organoid", "tissue_lysate"}


def derive_stratum(rec: dict) -> str:
    """tissue_ihc | cell_based | unclassified — derived from what the paper stained.

    The two strata answer different questions and must be counted separately. Cultured
    cells are never dewaxed, so they have NO antigen retrieval and usually no blocking
    step worth reporting: pooling them with tissue work does not dilute the retrieval
    signal, it contributes zero rows to it while inflating the paper count. Verified on
    the first two real papers — both cell/embryo work, both yielding 0/4 on retrieval.

    `cell_suspension` counts as cell_based for the same reason (see SUSPENSION_PREPS):
    the stratum is about which slots exist, not about where the cells came from. Any
    tissue-SECTION prep in the same paper still wins, so a paper that does both IHC on
    FFPE and flow on a dissociated tumour is tissue_ihc.
    """
    preps = set()
    for a in rec.get("applications", []) or []:
        pt = ((a.get("sample") or {}).get("prep_type") or {})
        if pt.get("stated"):
            preps.add(pt.get("value"))
    if preps & TISSUE_PREPS:
        return "tissue_ihc"
    if preps & SUSPENSION_PREPS:
        return "cell_based"
    return "unclassified"


def applicable_slots(app: Any, prep_type: Any = None) -> set:
    """Which slots this technique actually HAS. Not every parameter exists in every
    application, and scoring a paper against one that does not exist is not a measure of
    reporting — it is an arithmetic error that inflates the headline in our own favour.

    A western blot has no antigen retrieval, no fixative and no permeabilisation step: the
    protein is already denatured on a membrane. Marking those three "not reported" caps
    every WB paper at 6/9 = 67% before anyone has written a word. Flow cytometry has no
    retrieval and no section thickness. Cultured cells are never dewaxed, so no retrieval.

    Found 2026-09-14 when the corpus widened from IHC-only to all five applications."""
    a = str(app or "").upper()
    slots = set(COVERAGE_SLOTS)
    if a == "WB":
        return slots - {"fixation", "retrieval", "permeabilization"}
    if a in ("FACS", "ICC"):
        return slots - {"retrieval"}
    if a == "IF":
        # IF runs on tissue OR on cultured cells. Only tissue can have retrieval, and when
        # the paper does not say, do NOT assume the harder case — an unknown is not a gap.
        return slots if prep_type in TISSUE_PREPS else slots - {"retrieval"}
    return slots                      # IHC is tissue by definition


def section_applicable(app: Any, prep_type: Any = None) -> bool:
    a = str(app or "").upper()
    if a in ("WB", "FACS", "ICC"):
        return False
    return a == "IHC" or prep_type in TISSUE_PREPS


# ---------------------------------------------------------------- reagent class (v13)
# `antibodies[]` holds the PANEL, not only the immunoglobulins in it. A flow panel is a list
# of reagents sharing a tube, an incubation and a detector, and splitting it by whether each
# reagent happens to be an immunoglobulin would describe our taxonomy rather than the
# experiment - and would break the pairings that cross the boundary, because a biotinylated
# primary detected by streptavidin-BV785 is ONE primary/secondary pair.
#
# The price of one array is that every antibody count is one forgotten filter away from being
# wrong. So the filter is DERIVED here and never left to the caller, exactly as coverage is.
# `patient_specimen` — Rami's ruling, 2026-09-20. In a serology, autoantibody, crossmatch or
# vaccine-titre paper the specimen IS the primary detection reagent: patient serum, CSF or
# plasma, diluted 1:40 and incubated like any primary. It has no vendor, no catalogue number
# and no clone, and never will. Recorded as an antibody it made nine papers read as having
# failed to identify a reagent that cannot be identified — the same arithmetic error as asking
# a western blot about antigen retrieval. `antibodies_only()` excludes the class, which takes
# it out of the antibody count and the MDAR identification denominator while keeping it in the
# panel and in the incubation, so the protocol stays complete.
# v15, 2026-09-22 (D3). Two more classes, and only two. A content scan of the 454
# non-antibody rows found division tracers (CellTrace, CFSE) in 24 papers and DNA or
# cell-cycle dyes (propidium iodide, 7-AAD, iridium) in 44; counting beads, phalloidin and
# enzyme substrates appear once each and belong in the discussion as absences rather than in
# the schema. Rami deferred the wider list and asked for the numbers instead.
REAGENT_CLASSES = {"antibody", "patient_specimen",
                   "multimer", "streptavidin", "viability_dye", "lectin",
                   "labelled_ligand", "probe", "tracer", "dna_dye", "other"}


def reagent_class(a: dict) -> str:
    """A row's class, defaulting to `antibody` for records written before v13."""
    c = (a or {}).get("reagent_class")
    return c if c in REAGENT_CLASSES else "antibody"


# v15, 2026-09-22 (B7). `outsourced.kind` had no value for a boxed kit run to the
# manufacturer's instructions, nor for a stain abstracted from a hospital pathology report
# before the study began, and both were landing in `automated_platform` - so retrospective
# clinical immunology read as a wave of careless outsourcing.
#
# The two are scored differently on purpose, because the reporting failure is different.
# A VENDOR KIT stays in the coverage denominator: the composition is genuinely unavailable
# to a replicator, so the protocol genuinely cannot be repeated from the paper, and that the
# fault lies with the vendor rather than the authors is a point for the discussion, not a
# reason to stop counting. A CLINICAL_ROUTINE stain leaves it: the authors did not run a
# protocol, so there is no protocol they failed to describe, and scoring it is the same
# arithmetic error as asking a western blot about antigen retrieval.
# DELETED 2026-09-24. `clinical_routine` no longer exists: a stain the authors did not run
# is not an application, so it never reaches a denominator to be excluded from. The function
# is kept as a no-op so that older records and any caller still referencing it behave, and so
# that the corpus history stays readable. Nothing in the current vocabulary can make it true.
CLINICAL_ROUTINE = "clinical_routine"


def outsourced_excluded(application: Any) -> bool:
    """Always False. See the note above: the construct this tested was removed."""
    return False


def antibodies_only(reagents: Any) -> list:
    """The immunoglobulin rows of a panel. Use this wherever `antibodies[]` was iterated for
    an ANTIBODY count, an MDAR item, or an identification rate."""
    return [a for a in (reagents or []) if reagent_class(a) == "antibody"]


def detection_reagents(reagents: Any) -> list:
    """Everything that carries signal, whatever its class - what `direct_detection` must see.
    Blocking reagents are excluded: an Fc block detects nothing."""
    return [a for a in (reagents or []) if (a.get("role") or "") != "blocking"]


# A conjugate named on the antibody itself. Direct detection means there is no secondary
# step to report, and scoring a paper against one is the same arithmetic error as scoring a
# western blot against antigen retrieval.
_CONJUGATE = re.compile(
    r"(?i)(fitc|\bpe\b|pe[-\s]?cy\d|pe[-\s]?texas|percp|\bapc\b|apc[-\s]?cy\d|apc[-\s]?fire|"
    r"alexa\s*fluor|\baf\d{3}\b|\bbv\d{3}\b|\bbuv\d{3}\b|\bbb\d{3}\b|\bef\d{3}\b|"
    r"efluor|pacific\s*blue|vioblue|viogreen|brilliant\s*violet|brilliant\s*ultraviolet|"
    r"\bcy\d\b|dylight|irdye|\bhrp\b|horseradish|biotin|conjugat)")


def direct_detection(application: dict, antibodies: Any) -> bool:
    """Is this application read out WITHOUT a secondary antibody?

    True when the application has no secondary recorded AND every one of its primaries names
    its own conjugate. That is the standard flow-cytometry panel, and it is why FACS appeared
    to report a secondary incubation only 12% of the time: for most of those applications
    there is no secondary step in existence. Rami's ruling, 2026-09-16.

    Deliberately conservative. A paper that simply failed to mention its secondary looks the
    same as one that used none, so requiring EVERY primary to name a conjugate is what keeps
    an unreported secondary scoring as the reporting failure it is. An application with no
    antibodies recorded at all returns False - absence of evidence is not direct detection.
    """
    app = str(application.get("app") or "").upper()
    # v13: the whole panel minus blocking reagents. A PE-conjugated tetramer needs no
    # secondary and a biotinylated one does, so the rule that decides whether a secondary step
    # exists has to see the non-antibody reagents too.
    abs_ = detection_reagents(antibodies)
    mine = [a for a in abs_ if str(a.get("app") or "").upper() == app]
    # A-0085 fix 8. This was `pool = mine or abs_`: an application with no reagent tagged to
    # it was judged on every OTHER application's reagents. A fully conjugated FACS panel
    # therefore made the same paper's WB read as direct detection, which removed a
    # secondary-incubation reporting failure that the paper had in fact committed. An
    # application with no reagents of its own returns False, as the docstring above already
    # states: absence of evidence is not direct detection.
    pool = mine
    if not pool:
        return False
    if any((a.get("role") or "") == "secondary" for a in pool):
        return False
    prim = [a for a in pool if (a.get("role") or "") == "primary"]
    if not prim:
        return False
    def _conjugated(a):
        """Does THIS antibody name a conjugate?

        The recorded field wins. Until `conjugate` existed this could only be guessed by
        grepping the free text for a known fluorochrome name, and that guess fails on
        shorthand: three readers of immunology wave 1 reported panels written "A488" and
        "V450" where every antibody is directly conjugated and the regex matched none of
        them, so the application was scored as failing to describe a secondary antibody that
        does not exist. That is the exact arithmetic error `conjugate` was added to stop, and
        leaving the derivation to re-infer the fact by regex reproduced it one level down.

        `conjugate_type` alone is enough: a reader who can see it is a fluorochrome but
        cannot see WHICH one has still established that the antibody is conjugated.
        """
        if a.get("conjugate") or a.get("conjugate_type"):
            return True
        return bool(_CONJUGATE.search(" ".join(str(a.get(k) or "") for k in
                    ("target", "clone", "raw", "source_sentence", "table_row"))))
    return all(_conjugated(a) for a in prim)



def application_uses_antibody(application: dict, reagents: Any) -> bool:
    """Does THIS protocol use at least one antibody? Derived, v14.

    v13 widened `antibodies[]` to hold the whole panel, and a panel can now legitimately
    contain no antibody at all: a wave-2 paper images with WGA-AF633, DAPI and a Cy3B-labelled
    toxin - three fully identified reagents, zero immunoglobulins - which recorded as an `IF`
    application in a corpus about antibody staining. Such a protocol is kept, because the
    reagents and their conditions are real data, and counted for nothing, exactly as
    `companion_stains` are.

    Scoped to the protocol by `variant_label` when the reagents carry one, so a paper whose
    flow panel is antibodies and whose imaging is lectins does not have the imaging rescued by
    the flow.
    """
    label = application.get("protocol_label") if application.get("protocol_index") else None
    app = str(application.get("app") or "").upper()
    pool = []
    for a in (reagents or []):
        if str(a.get("app") or "").upper() not in (app, ""):
            continue
        vl = a.get("variant_label")
        if label is not None and vl is not None and vl != label:
            continue
        pool.append(a)
    pool = pool or list(reagents or [])
    return any(reagent_class(a) == "antibody" for a in pool)


def _applicable(application: dict, antibodies: Any = None,
                perm_applicability: str | None = None) -> set:
    """Which slots this application actually has, after the reagent- and target-level
    exemptions. Shared by both coverage derivations so the two can never disagree about
    the denominator - only about how demanding the numerator is."""
    sample = application.get("sample", {}) or {}
    prep = (sample.get("prep_type") or {}).get("value")
    ok = applicable_slots(application.get("app"), prep)
    if antibodies is not None and direct_detection(application, antibodies):
        ok = ok - {"secondary_incubation"}
    # A surface-only panel on an intact cell has no permeabilisation step to describe, and
    # scoring it against one is the arithmetic error `applicable_slots` exists to stop.
    # `unclear` deliberately stays APPLICABLE: an unadjudicated target must not quietly
    # leave the denominator in our own favour. Reported as a range until the targets are
    # settled. 2026-09-16.
    if perm_applicability == "not_needed":
        ok = ok - {"permeabilization"}
    # Rami's ruling, 2026-09-22 (B9). `detection` asks which readout turned binding into
    # signal: a chromogen, a fluorophore, a polymer-HRP system. In flow cytometry there is
    # only one possible answer and no choice to report, so asking a flow protocol to name
    # its detection method scores it against a step it does not have. Same arithmetic error
    # as asking a western blot about antigen retrieval, which `applicable_slots` already
    # fixed. The answer is not thereby lost: the conjugate is recorded per antibody.
    if (application.get("app") or "").upper() == "FACS":
        ok = ok - {"detection"}
    return ok


def derive_coverage(application: dict, antibodies: Any = None,
                    perm_applicability: str | None = None) -> dict:
    """Coverage is derived from the data, never asserted by the model.

    Three states, not two: True = the step is described, False = applicable but not
    described at all, None = the technique has no such step. None is excluded from every
    denominator.

    Since Rami's ruling of 2026-09-18 this is the COVERED reading: a step described without
    its reagent or parameters is covered, and the missing detail is counted by
    `derive_coverage_parameterised` instead of being silently folded in here. Both are
    stored on every application and both are reported, because they bracket the answer.

    `antibodies` is the record's antibody list. It is needed because one slot's
    applicability is a property of the REAGENTS, not of the technique: an application whose
    primaries are all directly conjugated has no secondary step to describe."""
    sample = application.get("sample", {}) or {}
    prep = (sample.get("prep_type") or {}).get("value")
    ok = _applicable(application, antibodies, perm_applicability)
    if outsourced_excluded(application):
        ok = set()                    # v15 (B7): a clinical-routine stain is not scored
    cov = {s: (slot_stated(s, application.get(s)) if s in ok else None)
           for s in COVERAGE_SLOTS}
    # Section thickness is a VALUE, not a step, so the ruling does not reach it: there is no
    # "described without detail" reading of a thickness that was never given.
    cov["sample.section_um"] = (section_um_stated(sample.get("section_um"))
                                if section_applicable(application.get("app"), prep) else None)
    # Rami's ruling, 2026-09-22 (D5). In flow and in short IF protocols the protein block IS
    # the staining buffer: PBS + 2% FBS, or a FACS buffer with BSA. There is no separate
    # blocking step to describe, and the paper states the protein in the incubation sentence.
    # 194 protocols in 114 papers were in that position, and 21% of ALL flow protocols in
    # each arm independently, which is why one reader called it the largest systematic
    # false negative in the flow arm.
    #
    # It satisfies blocking as DESCRIBED and never as specified, so these protocols land in
    # `bare_slots`, which is the honest place for them: the paper named a blocking agent
    # without describing a blocking step. The rule is deliberately not a loosening of
    # `blocking` itself, because that would let a bare "PBS" through.
    #
    # `named_only` does not qualify. "Resuspended in FACS buffer" with the composition given
    # nowhere names no protein, and counting it would manufacture coverage out of a word.
    sb = application.get("stain_buffer")
    if cov.get("blocking") is False and isinstance(sb, dict) and sb.get("stated") is True:
        cov["blocking"] = True
    return cov


def derive_coverage_parameterised(application: dict, antibodies: Any = None,
                                  perm_applicability: str | None = None) -> dict:
    """The strict reading of the same slots: described AND carrying something analysable.

    Same denominator as `derive_coverage`, harder numerator. Reporting only this one would
    understate what authors wrote; reporting only the other would overstate what a reader
    could act on."""
    sample = application.get("sample", {}) or {}
    prep = (sample.get("prep_type") or {}).get("value")
    ok = _applicable(application, antibodies, perm_applicability)
    cov = {s: ((slot_parameterised(s, application.get(s))
                and not slot_unmapped_only(s, application.get(s))) if s in ok else None)
           for s in COVERAGE_SLOTS}
    cov["sample.section_um"] = (section_um_stated(sample.get("section_um"))
                                if section_applicable(application.get("app"), prep) else None)
    return cov


def bare_slots(application: dict, antibodies: Any = None,
               perm_applicability: str | None = None) -> list:
    """The slots this application describes without specifying: the countable category.

    This list is the whole point of separating the two readings. It is what lets the paper
    say "washes are described in 71% of applications, but in 40% of those the buffer, the
    number and the duration are all absent" instead of picking one of those numbers and
    hoping the reader assumes the other."""
    ok = _applicable(application, antibodies, perm_applicability)
    return [s for s in COVERAGE_SLOTS if s in ok and slot_bare(s, application.get(s))]


def _fraction(cov: dict) -> float:
    judged = [v for v in cov.values() if v is not None]
    return round(sum(1 for v in judged if v) / len(judged), 3) if judged else 0.0


def coverage_fraction(application: dict) -> float:
    """Described ÷ APPLICABLE. Slots the technique does not have (None) are excluded from
    the denominator - dividing by 9 regardless would make a complete western blot look
    like a 67% one."""
    cov = application.get("coverage") or derive_coverage(application)   # already derived
    return _fraction(cov)


def coverage_fraction_parameterised(application: dict) -> float:
    """The same fraction under the strict reading."""
    cov = (application.get("coverage_parameterised")
           or derive_coverage_parameterised(application))
    return _fraction(cov)


def author_unreadable(raw: Any) -> str | None:
    """Reason this name cannot be parsed into 'surname i', or None.

    The companion to author_ambiguous. That one says "the split is undecidable"; this one
    says "characters were destroyed getting here". Anything left outside A-Za-z after
    _translit and accent folding - CJK, Cyrillic, Greek, Arabic, Hebrew - is replaced with
    a space by norm_author, which silently splits the name and yields a lab_id belonging to
    nobody. A refusal costs one labs.csv line; a wrong lab_id contaminates every ICC the
    corpus will ever produce, and does it invisibly."""
    txt = unicodedata.normalize("NFKD", _translit(str(raw or "")))
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    lost = sorted({c for c in txt if c.isalpha() and not ("A" <= c <= "Z" or "a" <= c <= "z")})
    if not lost:
        return None
    return ("author name contains characters this parser cannot fold to ASCII "
            + "(" + " ".join(lost) + "): the surname would be split at each one. "
            "Add a labs.csv row to settle it.")


def slot_stated(slot: str, d: Any) -> bool:
    e = _entries(d)
    return any(_slot_stated_one(slot, x) for x in e)


def slot_parameterised(slot: str, d: Any) -> bool:
    e = [x for x in _entries(d) if _slot_stated_one(slot, x)]
    return bool(e) and all(_slot_parameterised_one(slot, x) for x in e)


def slot_unmapped_only(slot: str, d: Any) -> bool:
    e = [x for x in _entries(d) if _slot_stated_one(slot, x)]
    return bool(e) and all(_slot_unmapped_only_one(slot, x) for x in e)


slot_usable = slot_parameterised          # old name kept working

