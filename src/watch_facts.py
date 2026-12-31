"""Evergreen horology cards for quiet news days, not newly reported events."""
from datetime import datetime, timedelta, timezone
from typing import Iterable

from src.models import Source, Story

IST = timezone(timedelta(hours=5, minutes=30))

# Hand-curated from the linked Wikipedia articles on 31 Dec 2026.
# IDs remain stable across editions, and all wording below is original.
# Each entry: slug, headline, summary, reader takeaway, article path.
FACTS = (
    (
        "tourbillon",
        "A tiny rotating cage inside a mechanical watch",
        "A tourbillon turns the balance and escapement together, originally to counter positional errors in the timekeeping mechanism.",
        "It is a miniature mechanical response to the problem of gravity and balance.",
        "Tourbillon",
    ),
    (
        "minute-repeater",
        "A watch that tells the time by sound",
        "A minute repeater sounds the hours, quarter-hours and remaining minutes with distinct tones.",
        "Its owner can read the time without seeing the dial.",
        "Repeater_%28horology%29",
    ),
    (
        "perpetual-calendar",
        "A calendar that knows about February",
        "A perpetual-calendar movement accounts for month lengths and leap years rather than treating every month as equally long.",
        "The calendar is a remarkable example of encoding a repeating rule in gears.",
        "Perpetual_calendar",
    ),
    (
        "equation-of-time",
        "Why sundials and watches sometimes disagree",
        "A sundial tracks the real Sun, whereas a uniformly running clock measures mean solar time. Their difference is called the equation of time.",
        "Some astronomical watch complications display this changing gap.",
        "Equation_of_time",
    ),
    (
        "patek-easter",
        "A pocket watch with the date of Easter",
        "Patek Philippe's 1989 Calibre 89 pocket watch includes Easter's date, a sidereal-time display and a celestial chart among its complications.",
        "A mechanical timepiece can encode astronomical and calendar calculations, not just hours.",
        "Complication_%28horology%29",
    ),
    (
        "chronograph",
        "A watch can run a separate stopwatch",
        "A chronograph measures elapsed time while the normal hour and minute display continues to tell the time.",
        "Those extra pushers and subdials are timing controls rather than decoration.",
        "Chronograph",
    ),
    (
        "chronometer",
        "A chronometer is not a chronograph",
        "A certified chronometer has a movement tested against established timekeeping accuracy criteria; the designation does not refer to a stopwatch.",
        "Two watches may look alike, yet the chronometer label tells you something about tested precision.",
        "Chronometer_watch",
    ),
    (
        "spring-drive",
        "A spring-powered watch with a continuously sweeping hand",
        "Seiko's Spring Drive uses a wound mainspring for energy but regulates a rotating wheel using a quartz reference and electromagnetic braking instead of a conventional balance.",
        "It combines mechanical energy storage with electronic speed regulation in an unusual hybrid.",
        "Spring_Drive",
    ),
    (
        "accutron",
        "The electronic watch that hummed instead of ticked",
        "Bulova's Accutron, introduced in 1960, regulated time using a vibrating tuning fork rather than a conventional balance wheel, producing a faint audible hum.",
        "A distinctive sound reveals a very different approach to regulating a watch.",
        "Bulova",
    ),
    (
        "peripheral-winding",
        "An automatic watch can wind from the edge",
        "Carl F. Bucherer developed a winding system with a rotating tungsten weight around the movement's perimeter rather than a conventional central rotor.",
        "This changes how the winding mechanism fits inside the case and leaves more of the movement visible.",
        "Automatic_watch",
    ),
    (
        "coaxial",
        "A mechanical escapement designed to slide less",
        "George Daniels's coaxial escapement substantially reduces sliding friction at the surfaces transferring energy to the regulating mechanism.",
        "Reducing friction is an engineering strategy for improving long-term timekeeping performance.",
        "Coaxial_escapement",
    ),
    (
        "skeleton",
        "A dial that exposes its own machinery",
        "A skeleton watch opens part of the dial or case structure so the wearer can see the mechanical movement at work.",
        "The movement itself becomes part of the visual design.",
        "Skeleton_watch",
    ),
    (
        "power-reserve",
        "The mechanical equivalent of a battery gauge",
        "A power-reserve indicator reveals how much winding remains in the mainspring and helps estimate when a mechanical watch needs winding again.",
        "It makes the watch's internal energy store visible to the wearer.",
        "Power_reserve_indicator",
    ),
    (
        "quartz-frequency",
        "Why a quartz watch often vibrates at 32,768 Hz",
        "A common quartz resonator frequency is 32,768 Hz, which equals 2 to the power of 15. Electronic divider stages can reduce it to one pulse per second.",
        "Digital frequency division turns a fast crystal vibration into a useful seconds signal.",
        "Quartz_clock",
    ),
    (
        "mystery-watch",
        "Hands that seem to float without a movement",
        "A mystery watch can use a transparent toothed wheel to transfer motion to hands that appear disconnected from the mechanism.",
        "The apparent illusion comes from clever mechanical design rather than magic.",
        "Mystery_watch",
    ),
    (
        "balance-spring",
        "The little spring that made portable timekeeping practical",
        "Adding a balance spring gave early balance wheels a natural oscillation frequency, making their pace less sensitive to changing driving force.",
        "A small vibrating system was central to making portable mechanical watches more accurate.",
        "Balance_wheel",
    ),
    (
        "apollo-speedmaster",
        "The first wristwatch worn on the lunar surface",
        "During Apollo 11, Neil Armstrong left his Omega Speedmaster inside the lunar module as a backup; Buzz Aldrin wore his when walking on the Moon.",
        "The Speedmaster became closely associated with space exploration through actual astronaut use.",
        "Omega_Speedmaster",
    ),
    (
        "diving-bezel",
        "Why the traditional dive-watch bezel turns one way",
        "The unidirectional bezel on traditional diving watches is designed so accidental movement increases rather than decreases the apparent elapsed time.",
        "Its asymmetric mechanism is a practical example of a fail-safe design choice.",
        "Diving_watch",
    ),
    (
        "tachymeter",
        "A watch bezel can calculate a rate",
        "A tachymeter scale converts elapsed seconds into a rate per hour when paired with a chronograph, for example the average speed over a known distance.",
        "A mechanical dial can serve as a simple analog calculator.",
        "Tachymeter_%28watch%29",
    ),
    (
        "antimagnetic",
        "Magnets are a design challenge for watches",
        "Antimagnetic watch designs can use movement materials chosen for low sensitivity to magnetic fields; magnetic resistance can also be tested against a standard.",
        "Material selection can protect timekeeping performance without changing the dial's appearance.",
        "Antimagnetic_watch",
    ),
    (
        "marine-chronometer",
        "Accurate time once helped sailors locate themselves",
        "A marine chronometer kept reference time aboard a ship so navigators could compare it with local time obtained from celestial observations and calculate longitude.",
        "Portable precision timekeeping was once an essential navigation technology.",
        "Marine_chronometer",
    ),
    (
        "casio-calendar",
        "An affordable digital icon with a calendar quirk",
        "Casio's F-91W, introduced in June 1989, has a calendar that does not store the year, so it cannot automatically account for leap days.",
        "Even a simple, iconic digital watch has an intriguing design trade-off.",
        "Casio_F-91W",
    ),
    (
        "pulsar-led",
        "Early digital watches did not keep the screen lit",
        "Hamilton's Pulsar Time Computer, introduced in 1972, used a red LED display that lit when the wearer pressed a button to conserve battery power.",
        "The user interface of early electronics was shaped by the limits of portable power.",
        "Pulsar_%28watch%29",
    ),
    (
        "hmt-citizen",
        "An Indian watchmaking milestone with a Japanese connection",
        "HMT established its Bengaluru watch factory with Citizen Watch of Japan in 1961. Its first batch of hand-wound wristwatches was released by Prime Minister Jawaharlal Nehru.",
        "The story illustrates the role of international manufacturing collaborations in India's watchmaking heritage.",
        "HMT_%28company%29",
    ),
)


def watch_facts(
    now: datetime, limit: int = 10, exclude_ids: Iterable[str] = (),
) -> list[Story]:
    """Rotate reference cards by IST date while respecting previously used IDs.

    published_at is the edition timestamp, not the date the subject happened.
    The coverage marker distinguishes these items from actual news.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("watch_facts requires a timezone-aware timestamp")
    count = max(0, min(limit, len(FACTS)))
    if not count:
        return []
    excluded = set(exclude_ids)
    # Advance ten positions/day so adjacent ten-card editions do not repeat.
    first = (now.astimezone(IST).date().toordinal() * 10) % len(FACTS)
    ordered = FACTS[first:] + FACTS[:first]
    result = []
    for slug, headline, summary, why_it_matters, page in ordered:
        fact_id = "watch-fact:" + slug
        if fact_id in excluded:
            continue
        result.append(Story(
            id=fact_id,
            headline=headline,
            summary=summary,
            why_it_matters=why_it_matters,
            category="watches",
            status="confirmed",
            score=50,
            coverage="evergreen",
            published_at=now,
            sources=[Source(
                name="Wikipedia",
                url="https://en.wikipedia.org/wiki/" + page,
                kind="reference",
            )],
            impact_tags=[],
        ))
        if len(result) == count:
            break
    return result
