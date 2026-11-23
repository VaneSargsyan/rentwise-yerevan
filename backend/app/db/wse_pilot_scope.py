"""Identity and verification scope for the sealed district-only WSE pilot."""

PILOT_RUN = 'wse-yerevan-initial-pilot'
PILOT_DATE = '2026-11-23'
PROFILE = 'wse_pilot_district_v1'
DISTRICT_CHECKLIST_VERSION = 2
DISTRICT_PURPOSES = frozenset(('statistical_analysis', 'educational_presentation'))


def district_pilot(run, summary):
    return (run['id'] == PILOT_RUN and run['origin'] == 'live'
            and summary.get('verification_profile') == PROFILE)
