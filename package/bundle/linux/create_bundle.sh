#!/bin/bash
# Usinix: AppImage para Linux.
# Baseado no create_bundle.sh do FreeCAD 26.3; diferenças marcadas com "Usinix".

set -e
set -x

conda_env="AppDir/usr"
# Usinix: USINIX_CONDA_ENV aponta para outro ambiente já compilado e instalado
origem="${USINIX_CONDA_ENV:-../../../.pixi/envs/default}"

mkdir -p ${conda_env}

cp -a ${origem}/* ${conda_env}

echo -e "\nDelete unnecessary stuff"
rm -rf ${conda_env}/include
find ${conda_env} -name \*.a -delete

# Usinix: escolhe o nome que existir no ambiente (freecad no pacote, FreeCAD na compilação local)
primeiro() { for n in "$@"; do if [ -e "${conda_env}/bin_tmp/$n" ]; then echo "$n"; return; fi; done; return 1; }

mv ${conda_env}/bin ${conda_env}/bin_tmp
mkdir ${conda_env}/bin
cp ${conda_env}/bin_tmp/$(primeiro freecad FreeCAD) ${conda_env}/bin/usinix
cp ${conda_env}/bin_tmp/$(primeiro freecadcmd FreeCADCmd) ${conda_env}/bin/usinixcmd
cp ${conda_env}/bin_tmp/ccx ${conda_env}/bin/
cp ${conda_env}/bin_tmp/python ${conda_env}/bin/
cp ${conda_env}/bin_tmp/pip ${conda_env}/bin/
cp ${conda_env}/bin_tmp/pyside6-rcc ${conda_env}/bin/
cp ${conda_env}/bin_tmp/gmsh ${conda_env}/bin/
cp ${conda_env}/bin_tmp/dot ${conda_env}/bin/
cp ${conda_env}/bin_tmp/unflatten ${conda_env}/bin/
cp ${conda_env}/bin_tmp/ffmpeg ${conda_env}/bin/ || echo "aviso: ffmpeg ausente"  # Usinix: vídeo em MP4
cp ${conda_env}/bin_tmp/branding.xml ${conda_env}/bin/  # Usinix: nome, splash e pasta de dados próprios
rm -rf ${conda_env}/bin_tmp

${conda_env}/bin/dot -c

sed -i '1s|.*|#!/usr/bin/env python|' ${conda_env}/bin/pip

# Usinix: o módulo Usinix vem em usr/Mod (instalado pelo CMake, como os outros módulos)
test -f ${conda_env}/Mod/Usinix/InitGui.py || { echo "erro: módulo Usinix ausente em usr/Mod"; exit 1; }

echo -e "\nCopying Icon and Desktop file"
# Usinix: atalho e ícone próprios
rm -f AppDir/*.desktop AppDir/*.svg AppDir/.DirIcon
cat > AppDir/org.usinix.Usinix.desktop <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Usinix
GenericName=CAD 3D da metal-mecânica
Comment=CAD 3D da metal-mecânica, em português: peças, chapa, estruturas, tubulação, vasos e desenho técnico
Exec=AppRun %F
Icon=org.usinix.Usinix
Terminal=false
Categories=Graphics;Science;Engineering;
MimeType=application/x-extension-fcstd;
DESKTOP
cp ../../../src/Mod/Usinix/Resources/icons/usinix.svg AppDir/org.usinix.Usinix.svg
# o appimagetool novo (out/2026) exige o ícone em PNG e o .DirIcon: o SVG sozinho não serve mais
cp ../../../src/Mod/Usinix/Resources/icons/usinix.png AppDir/org.usinix.Usinix.png
ln -sf org.usinix.Usinix.png AppDir/.DirIcon

# Usinix: atalho, ícone e descrição (AppStream) também em usr/share, onde as lojas de Linux procuram
# (AppImageHub). Os do FreeCAD que vêm no ambiente saem, para não haver dois programas no pacote.
rm -f ${conda_env}/share/applications/org.freecad.FreeCAD.desktop
rm -f ${conda_env}/share/metainfo/org.freecad.FreeCAD.metainfo.xml ${conda_env}/share/metainfo/org.freecad.FreeCAD.appdata.xml
mkdir -p ${conda_env}/share/applications ${conda_env}/share/metainfo \
         ${conda_env}/share/icons/hicolor/scalable/apps ${conda_env}/share/icons/hicolor/256x256/apps
cp AppDir/org.usinix.Usinix.desktop ${conda_env}/share/applications/
cp AppDir/org.usinix.Usinix.svg ${conda_env}/share/icons/hicolor/scalable/apps/
cp AppDir/org.usinix.Usinix.png ${conda_env}/share/icons/hicolor/256x256/apps/  # o usinix.png já é 256x256
sed -e "s/@VERSAO@/${BUILD_TAG:-0}/g" -e "s/@DATA@/$(date -u +%Y-%m-%d)/g" \
    org.usinix.Usinix.metainfo.xml.in > ${conda_env}/share/metainfo/org.usinix.Usinix.appdata.xml
# (nome .appdata.xml, aceito pelo AppStream: o teste do AppImageHub só lê e confere arquivos com esse final)

# Remove __pycache__ folders and .pyc files
find . -path "*/__pycache__/*" -delete
find . -name "*.pyc" -type f -delete

# reduce size
rm -rf ${conda_env}/conda
rm -rf ${conda_env}/conda-meta
rm -rf ${conda_env}/doc
rm -rf ${conda_env}/etc/conda
rm -rf ${conda_env}/lib/clang
rm -rf ${conda_env}/lib/cmake
rm -rf ${conda_env}/lib/gcc
rm -rf ${conda_env}/lib/libarcher.so.bak
rm -rf ${conda_env}/lib/libasan.*
rm -rf ${conda_env}/lib/libhwasan.*
rm -rf ${conda_env}/lib/libgmock*.*
rm -rf ${conda_env}/lib/libgtest.*
rm -rf ${conda_env}/lib/liblsan.*
rm -rf ${conda_env}/lib/libtsan.*
rm -rf ${conda_env}/lib/libubsan.*
rm -rf ${conda_env}/lib/libnode.so.*
rm -rf ${conda_env}/lib/libclang-cpp.so.*
rm -rf ${conda_env}/lib/libclang.so.*
rm -rf ${conda_env}/lib/libLLVM-*.so
rm -rf ${conda_env}/lib/libLLVM.so.*
rm -rf ${conda_env}/lib/libdrm*.so*
rm -rf ${conda_env}/lib/node_modules
rm -rf ${conda_env}/lib/objects-Release
rm -rf ${conda_env}/lib/perl5
rm -rf ${conda_env}/lib/python*/site-packages/conda
rm -rf ${conda_env}/lib/python*/site-packages/distlib
rm -rf ${conda_env}/lib/python*/site-packages/pandas/tests
rm -rf ${conda_env}/lib/python*/site-packages/pre_commit
rm -rf ${conda_env}/lib/python*/site-packages/pycparser
rm -rf ${conda_env}/lib/python*/site-packages/pyright*
rm -rf ${conda_env}/lib/python*/site-packages/qtpy/tests
rm -rf ${conda_env}/lib/python*/site-packages/tests
rm -rf ${conda_env}/lib/python*/site-packages/tornado
rm -rf ${conda_env}/lib/python*/site-packages/zstandard
rm -rf ${conda_env}/lib/qt6/bin
rm -rf ${conda_env}/libexec/gcc
rm -rf ${conda_env}/libexec/git-core
rm -rf ${conda_env}/man
rm -rf ${conda_env}/share/cmake
rm -rf ${conda_env}/share/cmake-*
rm -rf ${conda_env}/share/emacs
rm -rf ${conda_env}/share/git-core
rm -rf ${conda_env}/share/git-gui
rm -rf ${conda_env}/share/gitk
rm -rf ${conda_env}/share/gitweb
rm -rf ${conda_env}/share/gtk-doc
rm -rf ${conda_env}/share/info
rm -rf ${conda_env}/share/man
rm -rf ${conda_env}/share/swig
rm -rf ${conda_env}/share/vim
rm -rf ${conda_env}/aarch64-conda-linux-gnu
rm -rf ${conda_env}/x86_64-conda-linux-gnu

find . -name "*.h" -type f -delete
find . -name "*.cmake" -type f -delete

python_version=$(${conda_env}/bin/python -c 'import platform; print("py" + platform.python_version_tuple()[0] + platform.python_version_tuple()[1])')
version_name="Usinix_${BUILD_TAG}-Linux-$(uname -m)-${python_version}"

echo -e "\################"
echo -e "version_name:  ${version_name}"
echo -e "################"

pixi list -e default > AppDir/packages.txt || true
sed -i "1s/.*/\nLIST OF PACKAGES:/" AppDir/packages.txt

echo "Copying resources and compiling translations for the AppRun script..."
cp ../../../src/Gui/Icons/launch-error.svg AppDir/
for po in ./AppDir/locale/*/AppRun.po; do
    [ -e "${po}" ] || continue
    LC_MESSAGES_DIR="$(dirname "${po}")/LC_MESSAGES"
    mkdir -p "${LC_MESSAGES_DIR}"
    msgfmt -o "${LC_MESSAGES_DIR}/AppRun.mo" "${po}"
done

# Usinix: o cv2 vem com o caminho absoluto do ambiente de montagem gravado; vira relativo à pasta dele
"${conda_env}/bin/python" ../../scripts/corrigir_cv2.py "${conda_env}"

echo "Running Usinix command-line smoke test..."
if ! "${conda_env}/bin/usinixcmd" --safe-mode --version; then
    echo "Usinix command-line smoke test failed; the Linux bundle cannot start."
    exit 1
fi

echo "Running Usinix bundled Pivy smoke test..."
if ! "${conda_env}/bin/usinixcmd" --safe-mode --console "import pivy; from pivy import coin; print(pivy.__file__); print(coin.SoDB.getVersion())"; then
    echo "Usinix bundled Pivy smoke test failed; the Linux bundle cannot import the bundled Coin/Pivy runtime."
    exit 1
fi

# Usinix: o OpenCV (cv2) precisa importar no Python do pacote
if ! "${conda_env}/bin/python" -c "import cv2, numpy, networkx; print('cv2', cv2.__version__, 'numpy', numpy.__version__, 'networkx', networkx.__version__)"; then
    echo "erro: o cv2 (OpenCV) não importa no pacote Linux"
    exit 1
fi

# Usinix: appimagetool numa versão fixa e conferida (a "continuous" muda sem aviso: em 29/10/2026 passou
# a recusar o ícone só em SVG e travou a publicação). A 1.9.0 pede o desktop-file-validate.
AIT_VERSAO="1.9.0"
AIT_SHA256_x86_64="46fdd785094c7f6e545b61afcfb0f3d98d8eab243f644b4b17698c01d06083d1"
ait="appimagetool-$(uname -m).AppImage"
if ! command -v desktop-file-validate >/dev/null 2>&1; then
    (sudo -n apt-get install -y desktop-file-utils || (sudo -n apt-get update && sudo -n apt-get install -y desktop-file-utils)) \
        >/dev/null 2>&1 || echo "aviso: não deu para instalar o desktop-file-utils"
fi
esperado_var="AIT_SHA256_$(uname -m)"
esperado="${!esperado_var:-}"
curl -fL -o "$ait" "https://github.com/AppImage/appimagetool/releases/download/${AIT_VERSAO}/appimagetool-$(uname -m).AppImage"
if [ -n "$esperado" ] && ! echo "${esperado}  ${ait}" | sha256sum -c - ; then
    echo "erro: o appimagetool ${AIT_VERSAO} baixado não confere com a soma esperada"
    exit 1
fi
if ! command -v desktop-file-validate >/dev/null 2>&1; then
    # sem o validador a 1.9.0 não roda: usa a continuous (o AppDir já tem PNG e .DirIcon para ela)
    echo "aviso: sem desktop-file-validate; usando o appimagetool continuous"
    curl -fL -o "$ait" "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-$(uname -m).AppImage"
fi
chmod a+x "$ait"

echo -e "\nCreate the appimage"
chmod a+x ./AppDir/AppRun
# Usinix: sem atualização automática (zsync) por enquanto; a publicação é feita pelo GitHub Actions
./appimagetool-$(uname -m).AppImage \
  --comp zstd \
  --mksquashfs-opt -Xcompression-level \
  --mksquashfs-opt 22 \
  AppDir ${version_name}.AppImage

echo -e "\nCreate hash"
sha256sum ${version_name}.AppImage > ${version_name}.AppImage-SHA256.txt
