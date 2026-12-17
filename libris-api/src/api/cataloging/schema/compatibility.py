"""Checks that template JSON Pointer binds resolve in a bibliographic profile."""

from api.cataloging.schema.schemas import Profile, Template, TemplateField


class TemplateProfileCompatibilityError(ValueError):
    """Raised when a template bind does not identify a field in its profile."""


def template_profile_reference(template: Template) -> tuple[str | None, str | None]:
    """Resolve current and legacy profile reference shapes and reject contradictions."""
    nested_id = template.profile.id if template.profile else None
    nested_version = template.profile.version if template.profile else None
    if nested_id and template.profile_id and nested_id != template.profile_id:
        raise TemplateProfileCompatibilityError("template_profile_reference_mismatch")
    if nested_version and template.profile_version and nested_version != template.profile_version:
        raise TemplateProfileCompatibilityError("template_profile_reference_mismatch")
    return template.profile_id or nested_id, template.profile_version or nested_version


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
    if template.entity_type is not None and template.entity_type != profile.entity_type:
        raise TemplateProfileCompatibilityError("template_profile_entity_type_mismatch")
    profile_id, profile_version = template_profile_reference(template)
    if profile_id != profile.id or profile_version != profile.version:
        raise TemplateProfileCompatibilityError("template_profile_reference_mismatch")
    for section in template.sections:
        for field in section.fields:
            _validate_field(profile, field)
