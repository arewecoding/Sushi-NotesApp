"""Compatibility package for the relocated agent system.

The package path points at the domain implementation so historical nested
imports continue to resolve during the migration.
"""

from sushi.domains.agents import system as _system

__path__ = _system.__path__
