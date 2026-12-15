"""Where the sources and build files live. Override the references with environment variables."""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, 'build')
os.makedirs(BUILD, exist_ok=True)
REFS = os.path.join(ROOT, 'refs')
ALLO = os.environ.get('ALLO_VF', os.path.join(REFS, 'allo', 'fonts', 'variable', 'AlloVariable.ttf'))
PRET_SRC = os.environ.get('PRETENDARD_SRC', os.path.join(REFS, 'pretendard', 'src', 'Pretendard.glyphspackage'))
PRET_VF = os.environ.get('PRETENDARD_VF', os.path.join(REFS, 'pretendard', 'packages', 'pretendard', 'dist', 'public', 'variable', 'PretendardVariable.ttf'))


def build(name):
    return os.path.join(BUILD, name)
