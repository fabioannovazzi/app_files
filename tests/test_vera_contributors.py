from __future__ import annotations

from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
CONTRIBUTORS_PAGE = ROOT / "static" / "shared" / "vera" / "index.html"


def test_vera_contributor_photo_is_present_and_bound_to_its_name() -> None:
    html = CONTRIBUTORS_PAGE.read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("#contributors .contributor-list > li")

    assert cards, "The Vera contributors section should contain contributor cards."

    for card in cards:
        name_element = card.select_one(".contributor-name")
        assert name_element is not None, "Each contributor card must have a name."
        name = name_element.get_text(" ", strip=True)

        photos = card.select(".contributor-mark img")
        assert len(photos) == 1, f"{name} must have exactly one profile photo."

        photo = photos[0]
        photo_src = photo.get("src", "")
        expected_prefix = "/static/shared/vera/images/contributors/"
        assert photo_src.startswith(expected_prefix), (
            f"{name}'s photo must use a site-hosted contributor image, not an "
            "expiring external profile-photo URL."
        )
        local_photo = ROOT / photo_src.lstrip("/")
        assert local_photo.is_file() and local_photo.stat().st_size > 0, (
            f"{name}'s site-hosted profile photo must exist and not be empty."
        )
        assert photo.get("alt") == f"Foto di {name}", (
            f"{name}'s profile photo must be labelled with the same contributor name."
        )


def test_anna_vivoli_card_uses_her_linkedin_photo_and_approved_details() -> None:
    html = CONTRIBUTORS_PAGE.read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("#contributors .contributor-list > li")
    anna_cards = [
        card
        for card in cards
        if card.select_one(".contributor-name")
        and card.select_one(".contributor-name").get_text(" ", strip=True)
        == "Anna Vivoli"
    ]

    assert len(anna_cards) == 1, "Anna Vivoli must appear exactly once."
    anna_card = anna_cards[0]
    assert anna_card.select_one("a.contributor-row").get("href") == (
        "https://www.linkedin.com/in/anna-vivoli-333b84355/"
    )
    assert anna_card.select_one(".contributor-profile").get_text(" ", strip=True) == (
        "Consulente in Business Continuity e analisi pre-crisi per PMI · Mestre, Veneto"
    )
    assert anna_card.select_one(".contributor-role").get_text(" ", strip=True) == (
        "Mette alla prova Vera su controlli contabili e riconciliazioni, "
        "partendo da casi concreti."
    )
    assert anna_card.select_one(".contributor-mark img").get("src") == (
        "/static/shared/vera/images/contributors/anna-vivoli.jpg"
    )


def test_francesco_perini_card_uses_provided_photo_and_approved_details() -> None:
    html = CONTRIBUTORS_PAGE.read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("#contributors .contributor-list > li")
    perini_cards = [
        card
        for card in cards
        if card.select_one(".contributor-name")
        and card.select_one(".contributor-name").get_text(" ", strip=True)
        == "Francesco Perini"
    ]

    assert len(perini_cards) == 1, "Francesco Perini must appear exactly once."
    perini_card = perini_cards[0]
    assert perini_card.select_one("a.contributor-row").get("href") == (
        "https://www.linkedin.com/in/francesco-perini-33a5a520/"
    )
    assert perini_card.select_one(".contributor-profile").get_text(
        " ", strip=True
    ) == "Dottore Commercialista e Revisore Legale · Verona"
    assert perini_card.select_one(".contributor-role").get_text(" ", strip=True) == (
        "Porta in Vera l’esperienza maturata nell’affiancare le imprese nelle decisioni "
        "che riguardano attività e patrimonio."
    )
    assert perini_card.select_one(".contributor-mark img").get("src") == (
        "/static/shared/vera/images/contributors/francesco-perini.jpeg"
    )


def test_nicola_sciarra_card_and_photo_are_removed() -> None:
    html = CONTRIBUTORS_PAGE.read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    names = [
        name.get_text(" ", strip=True)
        for name in soup.select("#contributors .contributor-name")
    ]
    linkedin_links = [
        link.get("href") for link in soup.select("#contributors a.contributor-row")
    ]
    photo = ROOT / "static/shared/vera/images/contributors/nicola-sciarra.jpg"

    assert "Nicola Sciarra" not in names
    assert "https://www.linkedin.com/in/nicola-sciarra/" not in linkedin_links
    assert "contributors.sciarraRole" not in html
    assert not photo.exists()
