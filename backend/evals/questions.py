# ruff: noqa: RUF001
"""What a good search must find. Questions avoid the wording of the articles on purpose, and a
third of them are in Ukrainian or Polish, because the articles are only in English."""

# (question, article, question in the article that answers it)
KNOWLEDGE: list[tuple[str, str, str]] = [
    ("How can I reserve a slot with someone?", "booking-a-session", "How do I book a mentor?"),
    (
        "what is the maximum length of a meeting",
        "booking-a-session",
        "How long is a session and when can it start?",
    ),
    (
        "my request says expired, what does it mean",
        "booking-a-session",
        "What do the booking statuses mean?",
    ),
    (
        "this hour is greyed out and I can't choose it",
        "booking-a-session",
        "Why can't I book this time?",
    ),
    ("I need to call off tomorrow's meeting", "cancelling", "How do I cancel a session?"),
    ("Як скасувати заняття?", "cancelling", "How do I cancel a session?"),
    ("can we reschedule to Friday", "cancelling", "Can I move a session to another time?"),
    (
        "Чи можна перенести сесію на інший день?",
        "cancelling",
        "Can I move a session to another time?",
    ),
    (
        "the mentor is silent for two days",
        "cancelling",
        "What if the mentor does not answer my request?",
    ),
    ("what will 90 minutes cost me", "prices", "How much does a session cost?"),
    ("do you accept credit cards", "prices", "How do I pay?"),
    ("Як оплатити заняття?", "prices", "How do I pay?"),
    ("I have a small budget", "prices", "How do I find a cheaper mentor?"),
    ("where do I rate my mentor", "reviews", "When can I leave a review?"),
    ("I made a typo in my feedback", "reviews", "Can I change or delete my review?"),
    ("will the mentor see who wrote the feedback", "reviews", "Are reviews anonymous?"),
    ("Czy moja opinia jest anonimowa?", "reviews", "Are reviews anonymous?"),
    (
        "where does the star score come from",
        "reviews",
        "How is the rating of a mentor calculated?",
    ),
    ("someone in my town", "finding-a-mentor", "Can I find a mentor near me?"),
    ("Як знайти ментора поруч зі мною?", "finding-a-mentor", "Can I find a mentor near me?"),
    (
        "I can't decide, three people look good",
        "finding-a-mentor",
        "How do I choose between several mentors?",
    ),
    (
        "can you recommend someone before I sign up",
        "finding-a-mentor",
        "Can I get suggestions without an account?",
    ),
    ("I want to teach others here", "becoming-a-mentor", "How do I become a mentor?"),
    ("Jak zostać mentorem?", "becoming-a-mentor", "How do I become a mentor?"),
    ("which picture formats are allowed", "becoming-a-mentor", "How do I add a photo?"),
    ("will people know where I live", "becoming-a-mentor", "Is my address visible?"),
    (
        "I want to pause and not get requests for a month",
        "becoming-a-mentor",
        "How do I hide my profile for a while?",
    ),
    ("set the days when I teach", "working-hours", "How do I set my working hours?"),
    ("I am going on vacation", "working-hours", "How do I take a day off or a holiday?"),
    ("Я їду у відпустку, що робити?", "working-hours", "How do I take a day off or a holiday?"),
    (
        "my mentor lives in New York and I am in Warsaw",
        "working-hours",
        "How are time zones handled?",
    ),
    ("I can't remember my password", "account-security", "I forgot my password"),
    ("Забув пароль", "account-security", "I forgot my password"),
    ("enable 2FA", "account-security", "How do I turn on two-step login?"),
    (
        "verification mail never arrived",
        "account-security",
        "I did not get the confirmation email",
    ),
    ("the site signed me out by itself", "account-security", "Why was I logged out?"),
    (
        "will you remind me before the meeting",
        "notifications",
        "Will I be reminded about a session?",
    ),
    (
        "Чи прийде мені нагадування?",
        "notifications",
        "Will I be reminded about a session?",
    ),
    (
        "what to do before the first meeting",
        "getting-the-most",
        "How should I prepare for a session?",
    ),
    (
        "how many times a month should we talk",
        "getting-the-most",
        "How often should I meet a mentor?",
    ),
]

# (goal, skills of which a suitable mentor has at least one)
GOALS: list[tuple[str, set[str]]] = [
    ("I want my first job as a Python backend developer", {"Python", "FastAPI", "Django"}),
    ("Help me deploy containers to a cluster", {"Docker", "Kubernetes"}),
    ("I need someone who knows Kubernetes well", {"Kubernetes"}),
    ("I want to build iPhone apps", {"Swift"}),
    ("Хочу навчитися робити сайти на Vue", {"Vue"}),
    ("Готуюся до технічної співбесіди", {"Interview Prep", "System Design"}),
    ("I became a team lead and don't know how to run a team", {"Engineering Management", "Agile"}),
    ("I want to add ChatGPT-like features to my product", {"LLM Apps"}),
    ("Chcę nauczyć się uczenia maszynowego", {"Machine Learning", "Deep Learning"}),
    ("How do I make my interfaces look good and easy to use", {"UX Design", "UI Design", "Figma"}),
    ("I process terabytes of events and the jobs are slow", {"Apache Spark", "Data Engineering"}),
    ("Cross-platform mobile app from one codebase", {"Flutter", "React Native"}),
    ("Infrastructure as code in the cloud", {"Terraform", "AWS"}),
    ("I am afraid of speaking at conferences", {"Public Speaking"}),
    ("Enterprise services on the JVM", {"Java", "Kotlin", "Spring Boot"}),
]

# One-word searches: the case where full text is supposed to be better than vectors.
EXACT_TERMS = [
    "Kubernetes", "Apache Spark", "FastAPI", "Figma", "Terraform", "GraphQL", "Redis", "Kotlin",
    "MLOps", "Swift", "C#", "Rust", "Accessibility", "Public Speaking", "PostgreSQL", "Flutter",
]  # fmt: skip
