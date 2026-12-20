"""Run the catalog validator over every project catalog.

Style findings on printf fragments that a person has looked at are listed in
REVIEWED with the reason; every other finding fails the check.
"""
import glob, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validate_catalog import read_catalog, validate_catalog

CATALOGS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'locales', 'zh-CN', 'catalog')
FRAGMENT = 'fragment of a bracketed line that the game prints in several calls'
REVIEWED = {
    'CHP.EXE:050ccb': 'bracketed chapter title with a printf number',
    'COMBATII.EXE:076e62': FRAGMENT,
    'COMBATII.EXE:076e6f': FRAGMENT,
    'COMBATII.EXE:077082': FRAGMENT,
    'COMBATII.EXE:07783f': 'bracketed label, not markup',
    'COMBATII.EXE:077e9c': 'bracketed label, not markup',
    'COMBATII.EXE:078066': 'printf number after a label',
    'COMBATII.EXE:07806d': 'printf number after a label',
    'COMBATII.EXE:078074': 'printf number after a label',
    'COMBATII.EXE:07807b': 'printf number after a label',
}


def main():
    failed = 0
    for path in sorted(glob.glob(os.path.join(CATALOGS, '*.json'))):
        data = read_catalog(path)
        errors = [e for e in validate_catalog(data)
                  if not ('zh_style_review' in e and any(e.startswith(k + ':') for k in REVIEWED))]
        for e in errors:
            print('ERROR', os.path.basename(path), e)
        failed += len(errors)
        kinds = {}
        for e in data['strings']:
            kinds[e['disposition']] = kinds.get(e['disposition'], 0) + 1
        print(os.path.basename(path), len(data['strings']), kinds)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
