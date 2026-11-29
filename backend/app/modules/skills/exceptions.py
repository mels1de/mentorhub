from app.core.exceptions import ConflictError, NotFoundError


class SkillNotFoundError(NotFoundError):
    code = "skill_not_found"


class SkillExistsError(ConflictError):
    code = "skill_exists"
