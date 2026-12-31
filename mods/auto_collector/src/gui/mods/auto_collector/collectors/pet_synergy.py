# -*- coding: utf-8 -*-
"""Pet System daily first-click synergy collector (pure gain, no bonus changes)."""

from __future__ import unicode_literals

from adisp import adisp_process
from helpers import dependency

from ..core import CollectItem
from .base import BaseCollector


class PetFirstClickSynergyCollector(BaseCollector):
    """Claims only the daily pet first-click synergy points (never alters active bonus)."""

    collector_id = 'pet_synergy'
    label = u'Pes — denní synergie'

    def _import_api(self):
        from gui.pet_system.processor import FirstClickSynergyProcessor
        from gui.pet_system.synergy_helper import SynergyItem
        from skeletons.gui.pet_system import IPetSystemController

        return IPetSystemController, FirstClickSynergyProcessor, SynergyItem

    def is_available(self):
        try:
            ctrl_cls, _, _ = self._import_api()
            pet_ctrl = dependency.instance(ctrl_cls)
            return pet_ctrl is not None and bool(pet_ctrl.isEnabled)
        except ImportError:
            return False
        except Exception as exc:
            self._logger('Pet synergy is_available error: %s' % exc)
            return False

    def _get_ready_pet_id(self):
        ctrl_cls, _, synergy_item = self._import_api()
        pet_ctrl = dependency.instance(ctrl_cls)
        if pet_ctrl is None or not bool(pet_ctrl.isEnabled):
            return None
        if not pet_ctrl.isFirstClickEnable():
            return None
        pet_id = pet_ctrl.getActivePet()
        if pet_id is None:
            return None
        if not synergy_item.isFirstClickSynergyAvailable(pet_id):
            return None
        return pet_id

    def probe(self, callback):
        try:
            pet_id = self._get_ready_pet_id()
        except Exception as exc:
            self._logger('Pet synergy probe error: %s' % exc)
            pet_id = None
        if pet_id is None:
            callback(None)
            return
        callback(
            CollectItem(
                self.collector_id,
                self.get_label(),
                count=1,
                detail=u'',
            )
        )

    @adisp_process
    def collect(self, callback):
        try:
            ctrl_cls, proc_cls, _ = self._import_api()
            pet_id = self._get_ready_pet_id()
            if pet_id is None:
                callback(self._skipped())
                return
            pet_ctrl = dependency.instance(ctrl_cls)

            result = yield proc_cls(pet_id).request()
            if result is not None and getattr(result, 'success', False):
                # Trigger pet reaction animation only if proxy exists (non-fatal).
                try:
                    proxy = getattr(pet_ctrl, 'petProxy', None)
                    if proxy is not None and hasattr(proxy, 'firstClick'):
                        proxy.firstClick()
                except Exception:
                    pass
                callback(self._ok(self._tr('ok.pet_synergy')))
            else:
                msg = (
                    getattr(result, 'userMsg', u'')
                    if result is not None
                    else self._tr('err.empty_response')
                )
                callback(self._error(msg or self._tr('err.pet')))
        except Exception as exc:
            callback(self._error(exc))
