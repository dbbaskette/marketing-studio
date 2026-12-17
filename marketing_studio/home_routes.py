"""The home API's routes and what a phone on the private link may do with each: the Brands
routes, the decision for every route (PHONE), and where each answer holds a folder on this
computer, with what a phone is shown in its place (PHONE_HIDES). `page.Home` answers them."""
from studio_core import onboarding
from studio_core.document_library import context as library_context


# The Brands section's routes, each /api/brand-<name>.
BRAND_ROUTES = ('list', 'start', 'work', 'source', 'keep', 'extract', 'interpret', 'stop', 'part',
                'save', 'push', 'discard', 'file', 'documents', 'document', 'rebrand', 'rebrand-check',
                'rebrand-start', 'rebrand-stop', 'rebrand-clear')
REMOTE_BRANDS = ('Brands are made on the computer Marketing Studio runs on, where the sources, '
                 'your assistant and Git are. Open Marketing Studio there.')
REMOTE_PATHS = ('Studio installation folders are folders on the computer Marketing Studio runs on, '
                'so they are set only on that computer. Put them back as they were to save your '
                'other changes here.')
# What a phone on the private link may do with each route (GitHub issue #539): it cannot set
# or ask about a folder on this computer, and may give a repository web address. A route added
# without a decision here fails tests/test_home_phone.py.
HIDDEN = onboarding.HIDDEN
PHONE = {
    '/api/home-status': 'Allowed: saved work and studio readiness.' + HIDDEN,
    '/api/home': 'Allowed: the home snapshot (the private link itself left out).' + HIDDEN,
    '/api/computer': 'Allowed: a look at this computer’s tools; it takes no folder.' + HIDDEN,
    '/api/models': 'Allowed: an assistant’s models, read or looked up again; no folder.',
    '/api/shared': 'Allowed, except a change to a setting holding a folder (onboarding.for_phone).' + HIDDEN,
    '/api/setup': 'Allowed: finishes setup with the saved settings; it takes no folder.' + HIDDEN,
    '/api/open': 'Allowed: opens a studio, and gives a phone its bridge link.',
    '/api/connect': 'Allowed: joins a studio to the saved storage; it takes only a studio.' + HIDDEN,
    '/api/paths': 'Refused when an installation folder changes; the saved folders sent again pass.' + HIDDEN,
    '/api/graphics': 'Allowed: models listed; a key is refused (graphics.act).',
    '/api/brands': 'Names and states only; a skill folder is refused unread (brand_catalog.listed).',
    '/api/brands-repository': 'Allowed: the saved setting is got, answered without folders (brand_data.got).',
    '/api/research-site': 'Allowed: a web address is checked; no folder.',
    **{route: 'Allowed: the Document Library’s documents; the caller names and sets no folder.'
       + (HIDDEN if route in ('/api/library', '/api/library-upload', '/api/library-existing',
                              '/api/library-adopt') else '')
       for route in (*library_context.ROUTES, '/api/library-upload', '/api/library-download',
                     '/api/library-existing', '/api/library-adopt', '/api/library-hide')},
    **{f'/api/brand-{name}': 'Refused: Brands is used on the computer (REMOTE_BRANDS).'
       for name in BRAND_ROUTES},
}
# Where each route's answer holds a folder on this computer (a list's items as [], any one
# studio as *), and what a phone is given in its place (onboarding.phone_answer). A phone is
# shown none of them (GitHub issue #552, the owner's decision); a caller on this computer is
# answered as before. tests/test_home_phone.py walks every route, in each state that can name
# a folder, and keeps this list complete and true: a folder anywhere else in an answer to a
# phone fails there. A repository is hidden when the computer saved it as a folder, or as an
# address of this computer; an https or ssh address of another computer stays shown.
SET, FOLDER = onboarding.SET_THERE, onboarding.FOLDER_THERE
FOUND = 'Found on the computer'      # where Git or another tool was found
KEPT = 'its folder'                  # the page says: Kept in … on this computer.
SNAPSHOT_HIDES = {
    **onboarding.SHARED_FOLDERS,                    # the saved settings, as the form fills them
    'setup.paths.*': SET,                           # the studio installation folders saved here
    'studios[].path': FOLDER, 'studios[].configured_path': SET,   # each one, found and saved
    'studios[].workspace.workspace.root': FOLDER, 'studios[].workspace.workspace.repository': FOLDER,
    'studios[].workspace.to.root': FOLDER, 'studios[].workspace.to.repository': FOLDER,   # where it would join
    'studios[].workspace.summary': FOLDER, 'studios[].workspace.detail': FOLDER,   # the sentences that name them
    'computer.items[].detail': FOUND}
# Preparing the studios (a storage change, or setup with prepare), each studio's report.
PREPARED_HIDES = {
    'prepared.*.workspace.root': FOLDER, 'prepared.*.workspace.repository': FOLDER,
    'prepared.*.connect.from.root': FOLDER, 'prepared.*.connect.from.repository': FOLDER,
    'prepared.*.connect.to.root': FOLDER, 'prepared.*.connect.to.repository': FOLDER}
# Connecting a studio, its report: where its work was, and where it is now.
CONNECTED_HIDES = {
    'connected.workspace.root': FOLDER, 'connected.workspace.repository': FOLDER,
    'connected.from.root': FOLDER, 'connected.from.repository': FOLDER,
    'connected.to.root': FOLDER, 'connected.to.repository': FOLDER}
PHONE_HIDES = {
    '/api/home-status': {k: v for k, v in SNAPSHOT_HIDES.items() if k.startswith(('studios[]', 'computer.'))},
    '/api/home': SNAPSHOT_HIDES, '/api/paths': SNAPSHOT_HIDES,
    '/api/shared': {**SNAPSHOT_HIDES, **PREPARED_HIDES}, '/api/setup': {**SNAPSHOT_HIDES, **PREPARED_HIDES},
    '/api/connect': {**SNAPSHOT_HIDES, **CONNECTED_HIDES},
    '/api/computer': {'computer.items[].detail': FOUND},
    '/api/library': {'location': KEPT},              # the Document Library's folder
    '/api/library-upload': {'location': KEPT},
    '/api/library-adopt': {'location': KEPT},
    # Each studio's remembered workspace, and the sentence saying one is not there now.
    '/api/library-existing': {'workspaces[].shown': FOLDER, 'workspaces[].summary': FOLDER},
}
