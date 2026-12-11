"""The Codex features a confined worker must not have, kept once for every studio.

What a caller needs to know
---------------------------
    from studio_core.codex_features import CODEX_OFF
    for feature in CODEX_OFF:
        command += ['--disable', feature]

- The shared runner's Codex workers (shared_runner.agents) and Marketing Studio's brand
  job (marketing_studio.brand_job) switch off every feature named here. The last two are
  Codex's shell.
- CODEX_OFF stays one literal tuple: tests read it from this file's source.
"""

CODEX_OFF = ('apps', 'plugins', 'remote_plugin', 'plugin_sharing', 'browser_use',
             'browser_use_external', 'browser_use_full_cdp_access', 'computer_use',
             'in_app_browser', 'image_generation', 'multi_agent', 'hooks', 'skill_search',
             'tool_suggest', 'skill_mcp_dependency_install', 'worktrees', 'goals',
             'shell_tool', 'unified_exec')
