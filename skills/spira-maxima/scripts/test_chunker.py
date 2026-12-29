"""Checks for chunker.py. Stdlib only: python3 scripts/test_chunker.py"""
import chunker


def check(cond, what):
    if not cond:
        raise AssertionError(what)


# 38 syllables in 3 sentences (14 + 12 + 12): on paper 38 / 8 s = 4.75/s sat in the target band,
# but two sentence-end pauses leave ~7.2 s of speech (~5.3/s), and Omni cut the third sentence off.
THREE_SENTENCES = 'alpha bravo charlie delta. echo foxtrot golf hotel. india juliet kilo lima.'
OVERRIDES = {
    'alpha': 4, 'bravo': 4, 'charlie': 3, 'delta': 3,
    'echo': 3, 'foxtrot': 3, 'golf': 3, 'hotel': 3,
    'india': 3, 'juliet': 3, 'kilo': 3, 'lima': 3,
}


def test_sentence_pauses_count_against_the_clip():
    _, chunks = chunker.plan(THREE_SENTENCES, OVERRIDES)
    check(len(chunks) == 1 and chunks[0]['syllables'] == 38, f'expected one 38-syllable chunk, got {chunks}')
    check(chunks[0]['duration'] == 10, f'38 syllables over 3 sentences must take the 10 s clip, got {chunks[0]["duration"]} s')
    check(chunks[0]['band'] == 'fallback', f'band should be fallback, got {chunks[0]["band"]}')


def test_no_chunk_is_planned_over_the_ceiling_once_pauses_are_taken_out():
    _, chunks = chunker.plan(THREE_SENTENCES, OVERRIDES)
    for chunk in chunks:
        breaks = chunk['text'].count('.') - (1 if chunk['text'].rstrip().endswith('.') else 0)
        rate = chunk['syllables'] / (chunk['duration'] - chunker.PAUSE * breaks)
        check(rate <= chunker.CEILING, f'{rate:.2f}/s over the ceiling in {chunk}')


def test_one_sentence_keeps_its_rate():
    _, chunks = chunker.plan('alpha bravo charlie delta echo.', {'alpha': 4, 'bravo': 4, 'charlie': 4,
                                                                  'delta': 4, 'echo': 4})
    check(chunks[0]['duration'] == 4 and chunks[0]['band'] == 'target', f'20 syllables in one sentence is 4 s at 5.0/s, got {chunks[0]}')


if __name__ == '__main__':
    test_sentence_pauses_count_against_the_clip()
    test_no_chunk_is_planned_over_the_ceiling_once_pauses_are_taken_out()
    test_one_sentence_keeps_its_rate()
    print('ok')
