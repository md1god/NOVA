# Project Workflow (U8-2 slice)

1. Create manifest (
ova.project.json) with 
ame and entry.
2. Validate/load: python3 tools/nova_project.py nova.project.json --json
3. Run entry graph: python3 -m nova.cli run <entry> --json
4. Debug/inspect: python3 -m nova.cli inspect <entry> --json

This is a minimal build/run/debug workflow over existing CLI.
