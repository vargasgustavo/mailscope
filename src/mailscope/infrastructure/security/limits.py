"""Centralized resource limits (section 21)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Limits:
    max_nesting_depth: int = 8  # nested message/attachment recursion
    max_attachments_per_message: int = 2000
    max_eml_size: int = 512 * 1024 * 1024  # 512 MB single message
    max_zip_member_size: int = 1024 * 1024 * 1024  # 1 GB uncompressed per member
    max_zip_ratio: int = 200  # uncompressed/compressed ratio (ZIP bomb guard)
    max_zip_members: int = 2_000_000
    max_xml_size: int = 64 * 1024 * 1024
    max_tnef_size: int = 512 * 1024 * 1024
    max_html_render_size: int = 8 * 1024 * 1024
    max_index_body_chars: int = 200_000


LIMITS = Limits()
