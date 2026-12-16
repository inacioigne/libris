"""Checks that template JSON Pointer binds resolve in a bibliographic profile."""

from api.cataloging.schema.schemas import Profile, Template, TemplateField


class TemplateProfileCompatibilityError(ValueError):
    """Raised when a template bind does not identify a field in its profile."""


def _bind_segments(bind: str) -> tuple[bool, tuple[str, ...]]:
    """Return whether a bind is absolute and its decoded JSON Pointer segments."""
    if not bind:
        raise TemplateProfileCompatibilityError("bind vazio")

    absolute = bind.startswith("/")
    raw_segments = bind[1:].split("/") if absolute else bind.split("/")
    if any(not segment for segment in raw_segments):
        raise TemplateProfileCompatibilityError(f"bind inválido: {bind!r}")

    segments: list[str] = []
    for segment in raw_segments:
        decoded: list[str] = []
        index = 0
        while index < len(segment):
            char = segment[index]
            if char != "~":
                decoded.append(char)
                index += 1
                continue
            if index + 1 >= len(segment) or segment[index + 1] not in "01":
                raise TemplateProfileCompatibilityError(f"escape JSON Pointer inválido no bind {bind!r}")
            decoded.append("/" if segment[index + 1] == "1" else "~")
            index += 2
        segments.append("".join(decoded))
    return absolute, tuple(segments)


def _resolve_profile_field(profile: Profile, path: tuple[str, ...], bind: str):
    fields = profile.fields
    resolved = None
    for segment in path:
        resolved = fields.get(segment)
        if resolved is None:
            raise TemplateProfileCompatibilityError(
                f"bind {bind!r} não encontrado no profile {profile.id}@{profile.version}"
            )
        fields = resolved.fields or {}
    return resolved


def _validate_field(profile: Profile, field: TemplateField, parent_path: tuple[str, ...] = ()) -> None:
    path = parent_path
    if field.bind is not None:
        absolute, segments = _bind_segments(field.bind)
        path = segments if absolute else parent_path + segments
        _resolve_profile_field(profile, path, field.bind)

    for child in field.fields or []:
        _validate_field(profile, child, path)


def template_has_binds(template: Template) -> bool:
    return any(
        field.bind is not None or any(_field_has_bind(child) for child in field.fields or [])
        for section in template.sections
        for field in section.fields
    )


def _field_has_bind(field: TemplateField) -> bool:
    return field.bind is not None or any(_field_has_bind(child) for child in field.fields or [])


def validate_template_profile_compatibility(template: Template, profile: Profile | dict) -> None:
    """Require every declared template bind to resolve in the profile field tree."""
    if isinstance(profile, dict):
        profile = Profile.model_validate(profile)
    for section in template.sections:
        for field in section.fields:
            _validate_field(profile, field)
