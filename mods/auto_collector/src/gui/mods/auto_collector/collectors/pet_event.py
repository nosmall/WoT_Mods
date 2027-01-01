# -*- coding: utf-8 -*-
"""Pet System active event/gift collector (pure free reward + synergy, no player choice)."""

from __future__ import unicode_literals

from adisp import adisp_process
from helpers import dependency

from ..core import CollectItem
from .base import BaseCollector


class PetEventCollector(BaseCollector):
    """Claims the active free Pet System event (credits/reserves + synergy points)."""

    collector_id = 'pet_event'
    label = u'Pes — událost'

    def _import_api(self):
        from gui.pet_system.processor import PetEventOpenProcessor
        from skeletons.gui.pet_system import IPetSystemController

        return IPetSystemController, PetEventOpenProcessor

    def is_available(self):
        try:
            ctrl_cls, _ = self._import_api()
            pet_ctrl = dependency.instance(ctrl_cls)
            return pet_ctrl is not None and bool(pet_ctrl.isEnabled)
        except ImportError:
            return False
        except Exception as exc:
            self._logger('Pet event is_available error: %s' % exc)
            return False

    def _get_active_event_id(self):
        ctrl_cls, _ = self._import_api()
        pet_ctrl = dependency.instance(ctrl_cls)
        if pet_ctrl is None or not bool(pet_ctrl.isEnabled):
            return None
        unlocked = pet_ctrl.getUnlockedPets()
        if not unlocked:
            return None
        if not pet_ctrl.getActivePet():
            return None
        is_promo = getattr(pet_ctrl, 'isPetInHangarPromoting', None)
        if callable(is_promo) and is_promo():
            return None
        is_in_fs = getattr(pet_ctrl, 'isInEventFullscreen', None)
        if callable(is_in_fs) and is_in_fs():
            return None
        try:
            event_id = int(pet_ctrl.getActiveEvent() or 0)
        except (TypeError, ValueError):
            return None
        if event_id <= 0:
            return None
        return event_id

    def probe(self, callback):
        try:
            event_id = self._get_active_event_id()
        except Exception as exc:
            self._logger('Pet event probe error: %s' % exc)
            event_id = None
        if event_id is None:
            callback(None)
            return
        callback(
            CollectItem(
                self.collector_id,
                self.get_label(),
                count=1,
                detail=u'',
                dedupe_key=u'pet_event:%d' % event_id,
            )
        )

    @adisp_process
    def collect(self, callback):
        try:
            _, proc_cls = self._import_api()
            event_id = self._get_active_event_id()
            if event_id is None:
                callback(self._skipped())
                return

            result = yield proc_cls().request()
            if result is not None and getattr(result, 'success', False):
                try:
                    aux = getattr(result, 'auxData', None)
                    if isinstance(aux, dict):
                        self._debug(
                            'Pet event claimed (eventID=%s)' % aux.get('eventID', event_id)
                        )
                    else:
                        self._debug('Pet event claimed (eventID=%d)' % event_id)
                except Exception:
                    pass
                callback(self._ok(self._tr('ok.pet_event')))
            else:
                msg = (
                    getattr(result, 'userMsg', u'')
                    if result is not None
                    else self._tr('err.empty_response')
                )
                callback(self._error(msg or self._tr('err.pet_event')))
        except Exception as exc:
            callback(self._error(exc))
