from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError


class MentorNotFoundError(NotFoundError):
    code = "mentor_not_found"


class MentorProfileConflictError(ConflictError):
    code = "mentor_profile_conflict"


class UnknownSkillsError(BusinessRuleError):
    code = "unknown_skills"


class InvalidAvatarError(BusinessRuleError):
    code = "invalid_avatar"
