"""The home page's Document Library screen, as a part of `page.Home`: browsing, preview,
download, upload, Add existing work to library, and Remove from library or Restore. It
selects nothing for a project."""
import base64
import binascii

from studio_core import document_library
from studio_core.document_library import adopt as library_adopt
from studio_core.document_library import context as library_context

from . import catalog, workspaces
from .errors import WorkspaceError


class LibraryRoutes:
    def library(self, path, sent):
        """The Document Library screen: what every studio page answers, and here also an
        upload, a download, and Remove from library or Restore. Nothing selects context for
        a project, and no studio's workspace is read or changed by a removal."""
        try:
            if path in library_context.ROUTES:
                return library_context.answer(path, sent, 'marketing')
            if path in self.EXISTING:
                # Only the workspace each studio remembers in its own records is read: no
                # folder is searched, and no studio is started or set up.
                known = {identifier: workspaces.remembered(identifier)
                         for identifier in catalog.STUDIOS}
                if path == '/api/library-existing':
                    return library_adopt.preview(known)
                # One at a time, with the other changes made here: the preview is checked
                # again, and the library made the first time, under no lock of the library's.
                with self.changes:
                    return library_adopt.confirm(known, sent.get('signature'))
            if path == self.HIDE:
                # Hides the document from browsing and Add from library, or shows it again.
                # No revision is deleted; projects that pinned it keep their own copies.
                found = document_library.opened()
                if found is None:
                    raise document_library.LibraryError(library_context.NOT_MADE)
                # The library takes its own lock for the whole change, so Home is not held up.
                return {'document': found.hide(sent.get('id'), sent.get('hidden'))}
            if path == '/api/library-download':
                found = document_library.opened()
                if found is None:
                    raise document_library.LibraryError(library_context.NOT_MADE)
                revision = sent.get('revision')
                name, media, data = found.download(sent.get('id'), revision, sent.get('format'))
                return {'name': name, 'media': media, 'content': base64.b64encode(data).decode('ascii')}
            content = sent.get('content')
            try:
                if not isinstance(content, str) or not content:
                    raise ValueError
                data = base64.b64decode(content, validate=True)
            except (binascii.Error, ValueError):
                raise WorkspaceError('The file did not arrive whole. Choose it again.')
            # Making the library the first time (its folder, and its place in the shared
            # settings) is under no lock of the library's own, so it stays one at a time here.
            # Keeping the file is under the library's lock, and Home answers meanwhile.
            with self.changes:
                made = document_library.opened(create=True)   # an upload is an explicit use
            row = made.add_upload(sent.get('name'), data, title=sent.get('title') or None,
                                  operation=sent.get('operation'), studio='marketing')
            return {'document': row, 'location': document_library.location()['shown']}
        except document_library.LibraryError as error:
            raise WorkspaceError(str(error)) from error
