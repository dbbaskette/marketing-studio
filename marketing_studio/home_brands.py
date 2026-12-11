"""The home page's Brands section, as a part of `page.Home`: a front for Harness Brand's
pack commands and the person's assistant. Used only on this computer (REMOTE_BRANDS)."""
from . import brand_job, brand_rebrand, brand_skill, brand_store, server, shared
from .errors import WorkspaceError
from .home_routes import REMOTE_BRANDS


class BrandRoutes:
    def brands(self, path, sent):
        """The Brands section: a front for Harness Brand's pack commands and the person's
        assistant, on working copies kept outside the brands folder until Save."""
        if getattr(self.caller, 'remote', False):
            raise WorkspaceError(REMOTE_BRANDS)
        name = path.removeprefix('/api/brand-')
        key = sent.get('key')
        if name == 'work':
            return server.as_json(200, brand_store.view(key))
        if name == 'file':
            media, data = brand_store.file(key, sent.get('path'))
            return 200, media, data
        if name == 'stop':
            brand_store.stop(key)
            return server.as_json(200, brand_store.view(key))
        if name == 'discard':
            brand_store.discard(key)
            return server.as_json(200, {'discarded': key})
        if name == 'source':
            added = brand_store.add_source(key, sent.get('name'),
                                           brand_store.decode(sent.get('content')))
            return server.as_json(200, {**added, 'work': brand_store.view(key)})
        if name == 'keep':
            kept = brand_store.keep_source(key, sent.get('name'), sent.get('which'))
            return server.as_json(200, {**kept, 'work': brand_store.view(key)})
        if name == 'part':
            if sent.get('action') == 'accept':
                brand_store.accept(key, sent.get('part'))
            elif sent.get('action') == 'edit':
                brand_store.edit(key, sent.get('part'), sent.get('content'))
            else:
                raise WorkspaceError('Accept the part, or save your edit of it.')
            return server.as_json(200, brand_store.view(key))
        # Rebrand a Google file: one job at a time, read again by a reloaded page.
        if name == 'rebrand-stop':
            brand_rebrand.stop()
            return server.as_json(200, brand_rebrand.view())
        if name == 'rebrand-clear':
            brand_rebrand.clear()
            return server.as_json(200, brand_rebrand.view())
        values, problem = shared.read()
        if problem:
            raise WorkspaceError(problem)
        try:
            place = brand_store.storage(values)
        except WorkspaceError as failure:
            if name == 'list':
                return server.as_json(200, {'unavailable': str(failure), 'where': 'Shared settings, Brand'})
            raise
        if name == 'rebrand':
            return server.as_json(200, brand_rebrand.view(place))
        if name == 'push':
            if sent.get('confirm') is not True:
                raise WorkspaceError('Say yes to the push first.')
            return server.as_json(200, brand_store.push(place, sent.get('expected')))
        brand = values.get('brand') if isinstance(values.get('brand'), dict) else {}
        chosen = brand.get('skill') if isinstance(brand.get('skill'), str) and brand.get('skill') else None
        try:
            found = brand_skill.find(chosen, place.folder)
        except WorkspaceError as failure:
            if name == 'list':
                return server.as_json(200, {'unavailable': str(failure), 'where': place.where})
            raise
        if name == 'list':
            return server.as_json(200, {**brand_store.listing(found, place), 'rebrand': brand_rebrand.view(place)})
        if name == 'rebrand-check':
            return server.as_json(200, brand_rebrand.check(found, place, sent.get('source'), sent.get('brand')))
        if name == 'rebrand-start':
            if sent.get('confirm') is not True:
                raise WorkspaceError('Say yes to making the copy first.')
            return server.as_json(200, brand_rebrand.start(found, place, sent.get('source'), sent.get('brand'),
                                                           sent.get('review') is True, brand_job.choice(values)[0]))
        if name == 'documents':
            return server.as_json(200, brand_store.documents(found, place, sent.get('id')))
        if name == 'document':
            _, media, data = brand_store.document_file(found, place, sent.get('id'), sent.get('template'))
            return 200, media, data
        if name == 'start':
            work = brand_store.start(place, sent.get('kind'), sent.get('id'), sent.get('name'),
                                     sent.get('libraryKind'), sent.get('update') is True)
            return server.as_json(200, brand_store.view(work['key']))
        if name == 'extract':
            work = brand_store.record(key)
            if work['kind'] == 'library':
                job = brand_store.extract_library(found, key)
            else:
                templates, icons = sent.get('templates') or [], sent.get('icons') or []
                if not isinstance(templates, list) or not isinstance(icons, list):
                    raise WorkspaceError('Choose the templates and icon libraries from this page.')
                job = brand_store.extract_brand(found, key, sent.get('tokens'), templates, icons)
            brand_store.begin(key, 'extract', job)
            return server.as_json(200, brand_store.view(key))
        if name == 'interpret':
            job = brand_job.interpret(found, key, values, sent.get('part'), sent.get('note'))
            brand_store.begin(key, 'interpret', job, sent.get('part'))
            return server.as_json(200, brand_store.view(key))
        if name == 'save':
            return server.as_json(200, brand_store.save(found, place, key))
        raise WorkspaceError('That is not something Brands does.')
