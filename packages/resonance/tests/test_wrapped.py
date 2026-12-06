from resonance.wrapped import WrappedCard, match_cards, normalize_card_half, score_direction


def card(cid, facts, clues):
    return WrappedCard(cid, cid, normalize_card_half(facts), normalize_card_half(clues))


def test_normalize_aliases_and_bounds():
    h = normalize_card_half({"city": "NYC", "country": "USA", "age": 12, "zodiac": "Gemini", "joined": "2018-10", "artists": ["Tiffany Day", "tiffany day", ""]})
    assert h == {"city": "new york", "country": "united states", "zodiac": "gemini", "joined": (2018, 10), "artists": ["tiffany day"]}
    assert normalize_card_half({"age": True, "joined": "2018-13", "zodiac": "dragon"}) == {}


def test_exact_clues_score_one():
    facts = normalize_card_half({"city": "Helsinki", "age": 24, "zodiac": "gemini", "joined": "2019-03"})
    d = score_direction(facts, facts)
    assert d.score == 1.0 and d.candidate and not d.contradicted
    assert set(d.matched) == {"city", "age", "zodiac", "joined"}


def test_contradiction_rejects_even_with_high_score():
    clues = normalize_card_half({"city": "helsinki", "age": 24, "artists": ["a", "b", "c"], "joined": "2019"})
    facts = normalize_card_half({"city": "helsinki", "age": 31, "artists": ["a", "b", "c"], "joined": "2019"})
    d = score_direction(clues, facts)
    assert d.score > 0.6 and d.contradicted and not d.candidate


def test_too_little_evidence_is_not_a_candidate():
    d = score_direction(normalize_card_half({"zodiac": "leo"}), normalize_card_half({"zodiac": "leo"}))
    assert d.score == 1.0 and not d.candidate


def test_age_off_by_one_and_missing_month_still_match():
    d = score_direction(normalize_card_half({"city": "aachen", "age": 26, "joined": "2018"}),
                        normalize_card_half({"city": "Aachen", "age": 27, "joined": "2018-10"}))
    assert d.candidate and not d.contradicted


def test_match_cards_directions_and_order():
    me = card("me", {"city": "helsinki", "age": 24, "zodiac": "gemini"}, {"city": "oklahoma city", "age": 29, "zodiac": "leo"})
    twin = card("twin", {"city": "oklahoma city", "age": 29, "zodiac": "leo"}, {"city": "helsinki", "age": 24, "zodiac": "gemini"})
    mine_only = card("yours", {"city": "oklahoma city", "age": 29, "zodiac": "leo"}, {"city": "berlin", "age": 40})
    seeks_me = card("theirs", {"city": "lima", "age": 33}, {"city": "helsinki", "age": 24})
    nobody = card("nobody", {"city": "lima", "age": 50}, {"city": "lima", "age": 50})
    out = match_cards(me, [nobody, seeks_me, mine_only, twin, me])
    assert [(m.card.id, m.kind) for m in out] == [("twin", "mutual"), ("yours", "yours"), ("theirs", "theirs")]
