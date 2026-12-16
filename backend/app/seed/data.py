from app.modules.skills.models import SkillCategory as C

PASSWORD = "12312312"
DOMAIN = "example.com"  # reserved by RFC 2606: seeded emails can never reach a real inbox

SKILLS: dict[C, list[str]] = {
    C.LANGUAGE: ["Python", "JavaScript", "TypeScript", "Go", "Java", "Kotlin", "C#", "Rust", "C++"],
    C.FRONTEND: ["Vue", "React", "Angular", "CSS", "Accessibility"],
    C.BACKEND: ["FastAPI", "Django", "Node.js", "Spring Boot", "PostgreSQL", "Redis", "GraphQL"],
    C.MOBILE: ["Swift", "Flutter", "React Native", "Android"],
    C.DATA: ["SQL", "Data Engineering", "Pandas", "Apache Spark"],
    C.AI_ML: ["Machine Learning", "Deep Learning", "LLM Apps", "Computer Vision", "MLOps"],
    C.DEVOPS: ["Docker", "Kubernetes", "AWS", "Terraform", "CI/CD", "Linux"],
    C.DESIGN: ["UX Design", "UI Design", "Figma"],
    C.MANAGEMENT: ["Engineering Management", "Product Management", "Agile"],
    C.SOFT_SKILLS: ["Career Growth", "Interview Prep", "Public Speaking", "System Design"],
}

# (headline, skills a mentor on this track picks from)
TRACKS: list[tuple[str, list[str]]] = [
    ("Senior Python engineer", ["Python", "FastAPI", "Django", "PostgreSQL", "Redis", "Docker"]),
    ("Frontend lead (Vue)", ["Vue", "TypeScript", "JavaScript", "CSS", "Accessibility"]),
    ("React developer", ["React", "TypeScript", "JavaScript", "CSS", "GraphQL"]),
    ("Backend engineer, Go", ["Go", "PostgreSQL", "Redis", "Docker", "Kubernetes"]),
    ("Java & Spring architect", ["Java", "Kotlin", "Spring Boot", "PostgreSQL", "System Design"]),
    ("ML engineer", ["Python", "Machine Learning", "Deep Learning", "Pandas", "MLOps"]),
    ("LLM application developer", ["Python", "LLM Apps", "FastAPI", "Machine Learning"]),
    ("Data engineer", ["SQL", "Data Engineering", "Apache Spark", "Python", "AWS"]),
    ("DevOps / SRE", ["Docker", "Kubernetes", "Terraform", "AWS", "CI/CD", "Linux"]),
    ("iOS developer", ["Swift", "Accessibility", "CI/CD"]),
    ("Mobile developer (Flutter)", ["Flutter", "Android", "React Native"]),
    ("Product designer", ["UX Design", "UI Design", "Figma", "Accessibility"]),
    (
        "Engineering manager",
        ["Engineering Management", "Agile", "Career Growth", "Public Speaking"],
    ),
    ("Interview coach", ["Interview Prep", "System Design", "Career Growth"]),
]

BIO_OPENERS = [
    "I have spent the last {years} years building production systems as a {headline_lower}.",
    "{years} years in the industry, most of them as a {headline_lower}.",
    "I work as a {headline_lower} and have mentored more than {mentees} people so far.",
]
BIO_MIDDLES = [
    "I help with {skills}: code reviews, architecture questions and the parts docs skip.",
    "We can pair on real tasks in {skills}, or plan how you get from where you are to your next role.",  # noqa: E501
    "Bring a project in {skills}; we will look at it together and turn the hard parts into a plan.",
]
BIO_CLOSERS = [
    "Sessions are practical: you leave with notes and next steps.",
    "I am direct, patient and happy to explain the same thing twice.",
    "Beginners and experienced engineers are equally welcome.",
]

REVIEW_COMMENTS: dict[int, list[str]] = {
    5: [
        "Exactly what I needed. Clear explanations and a concrete plan for the next weeks.",
        "Went through my code line by line and found issues I had missed for months.",
        "Super helpful session, I finally understand how the pieces fit together.",
        "Great mentor: patient, well prepared and very practical.",
    ],
    4: [
        "Very useful, although we ran out of time for my last question.",
        "Good advice on architecture; I would have liked a few more examples.",
        "Helpful and friendly. Will book again.",
    ],
    3: [
        "Solid session, but a bit too general for my level.",
        "Some good points, though we spent long on basics I already knew.",
    ],
    2: ["We started late and the advice was not specific to my problem."],
}

# Several zones, so the demo shows the same weekly hours landing at different UTC times.
TIMEZONES = [
    "Europe/Kyiv",
    "Europe/Warsaw",
    "Europe/Berlin",
    "Europe/London",
    "America/New_York",
    "America/Toronto",
    "Asia/Kolkata",
]

# (city, country, latitude, longitude)
CITIES: dict[str, list[tuple[str, str, float, float]]] = {
    "Europe/Kyiv": [
        ("Kyiv", "Ukraine", 50.45, 30.52),
        ("Lviv", "Ukraine", 49.84, 24.03),
        ("Kharkiv", "Ukraine", 49.99, 36.23),
    ],
    "Europe/Warsaw": [
        ("Warsaw", "Poland", 52.23, 21.01),
        ("Kraków", "Poland", 50.06, 19.94),
        ("Wrocław", "Poland", 51.11, 17.03),
    ],
    "Europe/Berlin": [("Berlin", "Germany", 52.52, 13.40), ("Munich", "Germany", 48.14, 11.58)],
    "Europe/London": [
        ("London", "United Kingdom", 51.51, -0.13),
        ("Manchester", "United Kingdom", 53.48, -2.24),
    ],
    "America/New_York": [("New York", "United States", 40.75, -73.98)],
    "America/Toronto": [("Toronto", "Canada", 43.70, -79.40)],
    "Asia/Kolkata": [("Bengaluru", "India", 12.97, 77.59)],
}

# Weekly patterns as (weekdays, start, end), 0 = Monday.
SCHEDULES: list[list[tuple[tuple[int, ...], str, str]]] = [
    [((0, 1, 2, 3, 4), "18:00", "21:00")],
    [((0, 2, 4), "09:00", "12:00"), ((1, 3), "14:00", "17:00")],
    [((5, 6), "10:00", "14:00")],
    [((0, 1, 2, 3), "07:30", "09:00"), ((0, 1, 2, 3), "19:00", "21:30")],
    [((1, 3), "12:00", "15:00"), ((5,), "09:00", "13:00")],
]

# Threads of the demo mentor, as (written by the mentee, text). The first is with mentee@.
CHATS: list[list[tuple[bool, str]]] = [
    [
        (True, "Hi Olena! I'm preparing for my first backend interviews. Could we work on that?"),
        (False, "Hi Taras, sure. Which stack, and how soon are the interviews?"),
        (True, "Python and FastAPI. The first one is in about three weeks."),
        (False, "Good, that's enough time. Book a session and bring one task you got stuck on."),
        (True, "Booked for next week. Thank you!"),
    ],
    [
        (True, "Hello! Do you also review CVs, or only code?"),
        (False, "Both. Send the CV before the session so I can read it first."),
        (True, "Great, I'll send it tonight. Is a PDF fine?"),
    ],
    [
        (True, "Thanks for yesterday's session, the system design part really helped."),
        (False, "Glad to hear it. Try the URL shortener exercise and tell me how it goes."),
    ],
]
