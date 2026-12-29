# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for StoryForge Sidecar Engine"""

import os
import sys

block_cipher = None

# Resolve paths
spec_dir = os.path.dirname(os.path.abspath(SPEC))
backend_dir = os.path.normpath(os.path.join(spec_dir, '..', '..', 'backend'))

from PyInstaller.utils.hooks import collect_data_files
backend_datas = collect_data_files("opencc")

a = Analysis(
    [os.path.join(spec_dir, 'entry.py')],
    pathex=[backend_dir, spec_dir],
    binaries=[],
    datas=backend_datas,
    hiddenimports=[
        'flask',
        'flask_cors',
        'openai',
        'sqlalchemy',
        'pydantic',
        'pydantic.deprecated',
        'pydantic.deprecated.decorator',
        'dotenv',
        'fitz',
        'pymupdf',
        'charset_normalizer',
        'asgiref',
        'httpx',
        'httpcore',
        'anyio',
        'sniffio',
        'h11',
        'certifi',
        'idna',
        'app',
        'app.api',
        'app.models',
        'app.models.database',
        'app.models.project',
        'app.models.task',
        'app.services',
        'app.services.agents',
        'app.services.agents.architect',
        'app.services.agents.character',
        'app.services.agents.civilization',
        'app.services.agents.concept',
        'app.services.agents.consciousness',
        'app.services.agents.director',
        'app.services.agents.foreshadowing',
        'app.services.agents.mutation',
        'app.services.agents.narrative',
        'app.services.agents.reader',
        'app.services.agents.thematic',
        'app.services.agents.world',
        'app.utils',
        'app.utils.logger',
        'app.utils.retry',
        'app.utils.file_parser',
        'app.utils.frontmatter_parser',
        'app.utils.token_tracker',
        'app.utils.llm_client',
        'app.utils.llm_utils',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter', 'matplotlib', 'numpy', 'pandas', 'scipy',
        'PIL', 'IPython', 'notebook', 'sphinx',
    ],
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='storyforge-engine',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
