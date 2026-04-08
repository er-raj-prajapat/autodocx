"""Documentation generators for autodocx."""
from .architecture import generate_architecture
from .module_doc import generate_all_module_docs, generate_module_doc
from .readme import generate_readme

__all__ = [
    "generate_readme",
    "generate_module_doc",
    "generate_all_module_docs",
    "generate_architecture",
]
