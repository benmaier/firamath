'''Structural sanity checks for the OpenType MATH table of every built weight.

This guards against regressions like the `com.nagwa.MATHPlugin` migration breakage, where
`build.py` silently produced fonts with an empty or crashed MATH table. It is a fast,
engine-free check (no TeX required) suitable for CI right after `scripts/build.py`.

Usage:

    python test/test_math_table.py [build_dir]   # default: build/

Exits non-zero if any built font is missing or has an invalid MATH table.
'''

import glob
import os
import sys

from fontTools.ttLib import TTFont

# Weights that must be present and carry a complete MATH table.
EXPECTED_WEIGHTS = [
    'Thin', 'UltraLight', 'ExtraLight', 'Light', 'SemiLight', 'Book', 'Regular',
    'Medium', 'SemiBold', 'Bold', 'ExtraBold', 'Heavy', 'Ultra',
]


def _math_glyph_refs(table) -> set:
    '''Every glyph name referenced anywhere in the MATH table.'''
    refs = set()
    info = table.MathGlyphInfo
    refs |= set(info.MathItalicsCorrectionInfo.Coverage.glyphs)
    refs |= set(info.MathTopAccentAttachment.TopAccentCoverage.glyphs)
    if info.ExtendedShapeCoverage:
        refs |= set(info.ExtendedShapeCoverage.glyphs)
    variants = table.MathVariants
    for coverage, constructions in (
        (variants.VertGlyphCoverage, variants.VertGlyphConstruction),
        (variants.HorizGlyphCoverage, variants.HorizGlyphConstruction),
    ):
        refs |= set(coverage.glyphs)
        for construction in constructions:
            for record in construction.MathGlyphVariantRecord:
                refs.add(record.VariantGlyph)
            if construction.GlyphAssembly:
                for part in construction.GlyphAssembly.PartRecords:
                    refs.add(part.glyph)
    return refs


def check_font(path: str) -> list[str]:
    '''Return a list of problems (empty list means the font is fine).'''
    problems = []
    font = TTFont(path)
    if 'MATH' not in font:
        return ['no MATH table']
    table = font['MATH'].table
    info = table.MathGlyphInfo

    if info.MathItalicsCorrectionInfo.ItalicsCorrectionCount == 0:
        problems.append('empty ItalicCorrection')
    if info.MathTopAccentAttachment.TopAccentAttachmentCount == 0:
        problems.append('empty TopAccent')
    if table.MathVariants.VertGlyphCount == 0:
        problems.append('no vertical variants')
    if table.MathVariants.HorizGlyphCount == 0:
        problems.append('no horizontal variants')

    # A delimiter assembly must exist and reference real, present glyphs.
    glyph_set = set(font.getGlyphOrder())
    dangling = sorted(_math_glyph_refs(table) - glyph_set)
    if dangling:
        problems.append(f'{len(dangling)} dangling glyph refs, e.g. {dangling[:5]}')

    return problems


def main(build_dir: str) -> int:
    paths = sorted(glob.glob(os.path.join(build_dir, 'FiraMath-*.otf')))
    if not paths:
        print(f'ERROR: no FiraMath-*.otf found in "{build_dir}"; run scripts/build.py first.')
        return 1

    found_styles = {os.path.basename(p)[len('FiraMath-'):-len('.otf')] for p in paths}
    failed = False

    for weight in EXPECTED_WEIGHTS:
        if weight not in found_styles:
            print(f'FAIL {weight:12} font not built')
            failed = True

    for path in paths:
        problems = check_font(path)
        name = os.path.basename(path)
        if problems:
            failed = True
            print(f'FAIL {name:28} {"; ".join(problems)}')
        else:
            print(f'OK   {name}')

    print('\n' + ('PROBLEMS FOUND' if failed else 'All MATH tables valid.'))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'build'))
