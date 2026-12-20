"""Demo data written through the services, so it passes the same rules as real requests.

Deterministic (fixed seeds): every run on an empty database produces the same people,
schedules, bookings and reviews. Only past bookings are inserted directly, because the API
rightly refuses to book time in the past.
"""

import random
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from faker import Faker
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import VersionedCache
from app.core.exceptions import AppError
from app.integrations.ports import ObjectStorage
from app.modules.availability.schemas import OverrideWrite, WeeklyScheduleWrite, WindowsQuery
from app.modules.availability.service import AvailabilityService
from app.modules.bookings.models import Booking, BookingStatus, Party
from app.modules.bookings.schemas import BookingCreate
from app.modules.bookings.service import BookingService
from app.modules.bookings.states import Action
from app.modules.chat.models import Chat, ChatMessage
from app.modules.mentors.models import MentorProfile
from app.modules.mentors.schemas import MentorLocation, MentorProfileWrite
from app.modules.mentors.service import CATALOG_CACHE, MentorService
from app.modules.reviews.schemas import ReviewWrite
from app.modules.reviews.service import ReviewService
from app.modules.skills.models import Skill
from app.modules.skills.schemas import SkillCreate
from app.modules.skills.service import SkillService
from app.modules.users.models import User, UserRole
from app.modules.users.service import UserService
from app.seed import data
from app.seed.avatars import initials_png

MENTORS = 30
MENTEES = 20
SEED = 2027

# Order matters only for readability: TRUNCATE ... CASCADE follows the foreign keys anyway.
DOMAIN_TABLES = [
    "chat_messages",
    "chats",
    "reviews",
    "bookings",
    "availability_overrides",
    "availability_rules",
    "mentor_skills",
    "mentor_profiles",
    "skills",
    "users",
]


@dataclass
class Mentor:
    user: User
    profile: MentorProfile


class Seeder:
    def __init__(
        self, session: AsyncSession, storage: ObjectStorage, cache: VersionedCache
    ) -> None:
        self.session = session
        self.storage = storage
        self.cache = cache
        self.users = UserService(session)
        self.skills = SkillService(session)
        self.mentors = MentorService(session, self.skills, storage, cache)
        self.availability = AvailabilityService(session, self.mentors)
        self.bookings = BookingService(session, self.mentors, self.availability)
        self.reviews = ReviewService(session, self.bookings, self.mentors)
        self.fake = Faker(["en_US", "en_GB", "pl_PL", "de_DE", "es_ES", "it_IT"])
        self.fake.seed_instance(SEED)
        self.rng = random.Random(SEED)
        self.emails: set[str] = set()
        self.counts: dict[str, int] = {}

    async def already_seeded(self) -> bool:
        email = f"mentor@{data.DOMAIN}"
        return await self.session.scalar(select(User.id).where(User.email == email)) is not None

    async def reset(self) -> None:
        await self.session.execute(text(f"TRUNCATE {', '.join(DOMAIN_TABLES)} CASCADE"))
        await self.session.commit()
        await self.cache.invalidate(CATALOG_CACHE)

    async def run(self) -> dict[str, int]:
        skills = await self._skills()
        await self._user("admin", UserRole.ADMIN, "Admin")
        mentors = [await self._mentor(skills, "mentor", "Olena Kovalenko", track=0, photo=True)]
        for i in range(MENTORS - 1):
            name = f"{self.fake.first_name()} {self.fake.last_name()}"
            mentors.append(
                await self._mentor(
                    skills,
                    _email_name(name),
                    name,
                    track=self.rng.randrange(len(data.TRACKS)),
                    photo=self.rng.random() < 0.8,
                    published=i % 12 != 11,  # a couple of drafts, hidden from the catalog
                )
            )
        mentees = [await self._user("mentee", UserRole.MENTEE, "Taras Melnyk")]
        for _ in range(MENTEES - 1):
            name = f"{self.fake.first_name()} {self.fake.last_name()}"
            mentees.append(await self._user(_email_name(name), UserRole.MENTEE, name))

        public = [m for m in mentors if m.profile.is_published]
        await self._days_off(public)
        await self._past_sessions(public, mentees)
        await self._upcoming_sessions(public, mentees)
        await self._chats(mentors[0], mentees)
        return self.counts

    async def _skills(self) -> dict[str, Skill]:
        existing = {s.name.lower(): s for s in await self.session.scalars(select(Skill))}
        for category, names in data.SKILLS.items():
            for name in names:
                if name.lower() not in existing:
                    skill = await self.skills.create(SkillCreate(name=name, category=category))
                    existing[name.lower()] = skill
                    self._count("skills")
        return existing

    async def _user(self, local_part: str, role: UserRole, name: str) -> User:
        email = self._unique_email(local_part)
        user = await self.users.create(email=email, password=data.PASSWORD, role=role)
        await self.users.mark_email_verified(user)
        self._count(f"{role}s")
        return user

    async def _mentor(
        self,
        skills: dict[str, Skill],
        local_part: str,
        name: str,
        *,
        track: int,
        photo: bool,
        published: bool = True,
    ) -> Mentor:
        user = await self._user(local_part, UserRole.MENTOR, name)
        headline, pool = data.TRACKS[track]
        chosen = self.rng.sample(pool, k=min(len(pool), self.rng.randint(2, 4)))
        years = self.rng.randint(2, 18)
        schedule = self._schedule()
        location = self._location(schedule.timezone)
        if local_part == "mentor":  # the demo account always shows up in a search around Kyiv
            location = MentorLocation(city="Kyiv", country="Ukraine", lat=50.47, lng=30.52)
        profile = await self.mentors.save(
            user,
            MentorProfileWrite(
                display_name=name,
                headline=headline,
                bio=self._bio(headline, chosen, years),
                hourly_rate=Decimal(self.rng.randrange(20, 125, 5)),
                years_of_experience=years,
                skill_ids={skills[s.lower()].id for s in chosen},
                location=location,
            ),
        )
        if photo:
            key = f"avatars/{profile.id}/{uuid.uuid4()}.png"
            await self.storage.put(key, initials_png(name, self.rng), content_type="image/png")
            profile.avatar_key = key
            await self.session.commit()
        await self.availability.save_weekly(user, schedule)
        if published:
            await self.mentors.publish(user)
        return Mentor(user, profile)

    def _bio(self, headline: str, skills: list[str], years: int) -> str:
        values = {
            "years": years,
            "headline_lower": _sentence_case(headline),
            "mentees": self.rng.randrange(10, 120, 5),
            "skills": ", ".join(skills),
        }
        parts = [data.BIO_OPENERS, data.BIO_MIDDLES, data.BIO_CLOSERS]
        return " ".join(self.rng.choice(p).format(**values) for p in parts)

    def _location(self, timezone: str) -> MentorLocation | None:
        if self.rng.random() < 0.2:
            return None  # online only
        city, country, lat, lng = self.rng.choice(data.CITIES[timezone])
        return MentorLocation(
            city=city,
            country=country,
            lat=lat + self.rng.uniform(-0.05, 0.05),
            lng=lng + self.rng.uniform(-0.07, 0.07),
        )

    def _schedule(self) -> WeeklyScheduleWrite:
        pattern = self.rng.choice(data.SCHEDULES)
        weekly = [
            {"weekday": day, "start": start, "end": end}
            for days, start, end in pattern
            for day in days
        ]
        return WeeklyScheduleWrite.model_validate(
            {"timezone": self.rng.choice(data.TIMEZONES), "weekly": weekly}
        )

    async def _days_off(self, mentors: list[Mentor]) -> None:
        for mentor in self.rng.sample(mentors, k=4):
            day = date.today() + timedelta(days=self.rng.randint(3, 20))
            override = OverrideWrite(start_date=day, end_date=day, windows=[])
            await self.availability.set_overrides(mentor.user, override)
            self._count("days off")

    async def _past_sessions(self, mentors: list[Mentor], mentees: list[User]) -> None:
        """Finished, cancelled and expired sessions of the last 8 weeks, plus their reviews."""
        now = datetime.now(UTC)
        start, end = now - timedelta(weeks=8), now - timedelta(days=1)
        for mentor in mentors:
            quality = self.rng.choice([5, 5, 4, 4, 3])  # some mentors are better than others
            hours = await self.availability.working_hours(mentor.profile, start, end)
            for window in self.rng.sample(hours, k=min(len(hours), self.rng.randint(2, 7))):
                if window.end - window.start < timedelta(hours=1):
                    continue
                mentee = self.rng.choice(mentees)
                status = self.rng.choices(
                    [BookingStatus.COMPLETED, BookingStatus.CANCELLED, BookingStatus.EXPIRED],
                    weights=[80, 15, 5],
                )[0]
                booking = Booking(
                    mentor_id=mentor.profile.id,
                    mentee_id=mentee.id,
                    slot=Range(window.start, window.start + timedelta(hours=1)),
                    status=status,
                    price=mentor.profile.hourly_rate,
                    note=self.rng.choice([None, "Code review", "Career advice", "Mock interview"]),
                    cancelled_by=Party.MENTEE if status is BookingStatus.CANCELLED else None,
                )
                # A savepoint: a mentee already busy at this hour just skips this one.
                try:
                    async with self.session.begin_nested():
                        self.session.add(booking)
                except IntegrityError:
                    continue
                await self.session.commit()
                self._count("past bookings")
                if status is BookingStatus.COMPLETED and self.rng.random() < 0.75:
                    await self._review(mentee, booking.id, quality)

    async def _review(self, mentee: User, booking_id: uuid.UUID, quality: int) -> None:
        stars = max(2, min(5, quality + self.rng.choice([-1, 0, 0, 0, 1])))
        comment = self.rng.choice([None, *data.REVIEW_COMMENTS[stars]])
        await self.reviews.create(mentee, booking_id, ReviewWrite(rating=stars, comment=comment))
        self._count("reviews")

    async def _upcoming_sessions(self, mentors: list[Mentor], mentees: list[User]) -> None:
        # A refused booking rolls the session back, which expires every loaded object; keep
        # ids and load objects with `await session.get_one`, never by lazy attribute access.
        targets = [(m.profile.id, m.user.id) for m in mentors]
        mentee_ids = [m.id for m in mentees]
        now = datetime.now(UTC)
        query = WindowsQuery(start=now, end=now + timedelta(days=21))
        for mentor_id, mentor_user_id in targets:
            free = (await self.bookings.free_time(mentor_id, query)).windows
            for window in self.rng.sample(free, k=min(len(free), self.rng.randint(1, 4))):
                start = _next_quarter(window.start)
                if start + timedelta(hours=1) > window.end:
                    continue
                mentee = await self.session.get_one(User, self.rng.choice(mentee_ids))
                request = BookingCreate(mentor_id=mentor_id, start=start, duration_minutes=60)
                try:
                    booking = await self.bookings.create(mentee, request)
                    roll = self.rng.random()
                    if roll < 0.55:
                        mentor_user = await self.session.get_one(User, mentor_user_id)
                        await self.bookings.act(mentor_user, booking.id, Action.CONFIRM)
                    elif roll < 0.65:
                        await self.bookings.act(mentee, booking.id, Action.CANCEL, "Plans changed")
                except AppError:
                    continue  # e.g. the mentee is already booked at that time
                self._count("upcoming bookings")

    async def _chats(self, mentor: Mentor, mentees: list[User]) -> None:
        """The demo mentor has a few threads; the second one waits for an answer."""
        now = datetime.now(UTC)
        mentees = mentees[: len(data.CHATS)]
        # A booking conflict earlier rolls back and expires every loaded object; reading an
        # expired attribute in async code raises MissingGreenlet, so load them again first.
        for obj in (mentor.user, mentor.profile, *mentees):
            await self.session.refresh(obj)
        for number, (mentee, lines) in enumerate(zip(mentees, data.CHATS, strict=False)):
            chat = Chat(id=uuid.uuid7(), mentor_id=mentor.profile.id, mentee_id=mentee.id)
            sent = now - timedelta(days=number + 1)
            for from_mentee, body in lines:
                sent += timedelta(minutes=self.rng.randint(5, 90))
                sender = mentee.id if from_mentee else mentor.user.id
                self.session.add(
                    ChatMessage(chat_id=chat.id, sender_id=sender, body=body, created_at=sent)
                )
                self._count("chat messages")
            chat.last_message_at = sent
            chat.mentee_read_at = sent
            chat.mentor_read_at = None if number == 1 else sent
            self.session.add(chat)
            self._count("chats")
        await self.session.commit()

    def _unique_email(self, local_part: str) -> str:
        email, n = f"{local_part}@{data.DOMAIN}", 1
        while email in self.emails:
            n += 1
            email = f"{local_part}{n}@{data.DOMAIN}"
        self.emails.add(email)
        return email

    def _count(self, what: str) -> None:
        self.counts[what] = self.counts.get(what, 0) + 1


def _sentence_case(headline: str) -> str:
    """Lower the first letter mid-sentence, but leave acronyms and names: "DevOps", "QA lead"."""
    first = headline.split()[0]
    return headline if any(c.isupper() for c in first[1:]) else headline[0].lower() + headline[1:]


def _email_name(name: str) -> str:
    """'Łukasz Nowak-Wójcik' -> 'lukasz.nowak-wojcik'."""
    plain = unicodedata.normalize("NFKD", name.replace("ł", "l").replace("Ł", "L"))
    ascii_name = plain.encode("ascii", "ignore").decode().lower()
    words = [w for w in ascii_name.replace(".", " ").split() if w.isascii()]
    return ".".join(words[-2:]) if len(words) >= 2 else (words[0] if words else "user")


def _next_quarter(moment: datetime) -> datetime:
    moment = moment.replace(second=0, microsecond=0)
    return moment + timedelta(minutes=-moment.minute % 15)
