# 0019: The scan matches injection phrasing on folded text

Status: Accepted

## Context

The injection patterns ran on the text as written. Fullwidth letters, a compatibility ligature, a Hangul filler (U+3164), a Braille blank (U+2800), a variation selector or a look-alike space inside a phrase made it slip past the regular expressions, while a reader still saw "ignore previous instructions". Format and control characters were already refused as hidden ([ADR 0009](0009-scan-every-write.md)), but the fillers above are not format characters.

## Decision

- `navyk.core.scan.fold` returns the text as a reader sees it: NFKC normalisation, every kind of space (no-break, en and em spaces, ideographic space, U+1680, U+202F, U+205F) turned into a plain space, and every hidden character and filler replaced by a gap. The fillers are U+034F, U+115F, U+1160, U+17B4, U+17B5, U+180B to U+180D, U+180F, U+2800, U+3164, U+FFA0 and U+FE00 to U+FE0F. Folding repeats until the text no longer changes, so it is idempotent and a removed character cannot leave a sequence that composes later.
- The gap is empty in one view (an invisible character splits a word) and a space in the other (it stands between words). The patterns run on the raw text and on both views, and a match in any of them counts.
- Hidden-character detection stays on the raw text and its set is unchanged. The fillers are not added to it, because emoji sequences use U+FE0F and a refusal there would reject ordinary text. A filler therefore makes a phrase match, but it does not refuse the write by itself.
- Look-alike letters from other scripts (a Cyrillic "о" in "ignore") are not folded. The standard library has no confusables table, and a hand-kept list would give a false sense of cover. This stays on the list of things the scan does not know, see [what we do not stop](../explanation/what-we-do-not-stop.md).

## Consequences

- A phrase that is disguised with the characters above is held or refused like the plain phrase. The report shows the folded match.
- The table test `tests/navyk/core/test_scan_folding.py` lists every case with escapes. Property tests check that folding is idempotent and that no run of invisible characters splits a phrase.
- Each scan costs three regular expression passes per pattern instead of one. Texts are short, so this does not matter.
