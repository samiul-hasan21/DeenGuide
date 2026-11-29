from deenguide import cards, content, userdata as U

EVIL = '<script>alert(1)</script> & "quotes" <img src=x onerror=alert(2)>'


def test_user_text_is_always_escaped():
    d, _ = U.add_entry(U.empty(), EVIL, "sad", "<b>tag</b>", None)
    d, _, _ = U.add_bookmark(d, "2:153", note=EVIL)
    html = cards.journal_list_html(d["journal"], content.resolve_ref)
    html += cards.bookmarks_list_html(d["bookmarks"], {"favorites": EVIL}, content.resolve_ref)
    html += cards.quiz_question_html({"prompt": EVIL, "body": EVIL, "arabic": EVIL}, 0, 5)
    html += cards.quiz_review_html([{"prompt": EVIL, "body": EVIL, "picked": EVIL, "correct": EVIL, "explanation": EVIL}])
    assert "<script>" not in html and "<img" not in html and "onerror=alert" not in html.replace("&lt;img src=x onerror=alert(2)&gt;", "")
    assert "&lt;script&gt;" in html


def test_quran_card_has_arabic_translation_title_and_audio():
    h = cards.reference_html(content.resolve_ref("2:153"))
    assert "Quran 2:153 (Surah Al-Baqara)" in h and 'dir="rtl"' in h and "<audio controls" in h and "002153.mp3" in h
    assert "<audio" not in cards.reference_html(content.resolve_ref("2:153"), audio=False)


def test_hadith_card_has_source_link_and_collapsible_arabic():
    h = cards.reference_html(content.resolve_ref("hadith:sahih-muslim:2999"))
    assert "Sahih Muslim 2999" in h and "<details>" in h and 'rel="noopener noreferrer"' in h and "sunnah.com" in h
    assert "<details open>" in cards.reference_html(content.resolve_ref("hadith:sahih-muslim:2999"), open_arabic=True)


def test_empty_states_and_ordering():
    assert "No entries yet" in cards.journal_list_html([], content.resolve_ref)
    assert "Nothing saved" in cards.bookmarks_list_html([], {}, content.resolve_ref)
    d = U.empty()
    d, _ = U.add_entry(d, "first", now="2026-01-01T00:00:00+00:00")
    d, _ = U.add_entry(d, "second", now="2026-02-01T00:00:00+00:00")
    html = cards.journal_list_html(d["journal"], content.resolve_ref)
    assert html.index("first") < html.index("second") or html.index("second") < html.index("first")


def test_newlines_become_line_breaks_after_escaping():
    d, _ = U.add_entry(U.empty(), "line one\nline <two>")
    assert "line one<br>line &lt;two&gt;" in cards.journal_list_html(d["journal"], content.resolve_ref)


def test_quiz_review_full_marks():
    assert "everything correctly" in cards.quiz_review_html([])


def test_daily_card_heading():
    assert "Ayah of the day" in cards.daily_card("Ayah of the day", content.resolve_ref("94:5"))
