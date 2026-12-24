#!/usr/bin/env bash
# Builds a STATIC FFmpeg for Android (aarch64) with the same encoders the
# Windows build ships (libmp3lame for MP3, native AAC, libvorbis for OGG),
# so the mobile app keeps every feature of the original.
#
# Runs on ubuntu-latest (GitHub Actions). Output: build-ffmpeg-work/dist/ffmpeg
set -euo pipefail

NDK_VERSION="r26d"
FFMPEG_VERSION="6.1.1"
LAME_VERSION="3.100"
OGG_VERSION="1.3.5"
VORBIS_VERSION="1.3.7"

ROOT="$(pwd)/build-ffmpeg-work"
mkdir -p "$ROOT/src" "$ROOT/prefix" "$ROOT/dist"
cd "$ROOT"

echo "==> Android NDK $NDK_VERSION"
curl -fsSL -o ndk.zip "https://dl.google.com/android/repository/android-ndk-${NDK_VERSION}-linux.zip"
unzip -q ndk.zip
rm -f ndk.zip
NDK="$ROOT/android-ndk-$NDK_VERSION"

TC="$NDK/toolchains/llvm/prebuilt/linux-x86_64"
export PATH="$TC/bin:$PATH"
SYSROOT="$TC/sysroot"
HOST=aarch64-linux-android24
CC="$TC/bin/${HOST}-clang"
CXX="$TC/bin/${HOST}-clang++"
AR="$TC/bin/llvm-ar"
RANLIB="$TC/bin/llvm-ranlib"
STRIP="$TC/bin/llvm-strip"
PREFIX="$ROOT/prefix"

export CFLAGS="-Os -fPIC"
export CPPFLAGS="-I$PREFIX/include"
export LDFLAGS="-L$PREFIX/lib"
export PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig"
# Cross toolchain must be exported so EVERY configure (ogg/vorbis/lame)
# uses the Android compiler, not the host gcc.
export CC="$TC/bin/${HOST}-clang"
export CXX="$TC/bin/${HOST}-clang++"
export AR="$TC/bin/llvm-ar"
export RANLIB="$TC/bin/llvm-ranlib"
export STRIP="$TC/bin/llvm-strip"

echo "==> libogg $OGG_VERSION"
cd "$ROOT/src"
curl -fsSL -o libogg.tar.gz "https://downloads.xiph.org/releases/ogg/libogg-${OGG_VERSION}.tar.gz"
tar xzf libogg.tar.gz
cd "libogg-$OGG_VERSION"
./configure --host=aarch64-linux-android --prefix="$PREFIX" --disable-shared --enable-static --disable-docs
make -j"$(nproc)"
make install

echo "==> libvorbis $VORBIS_VERSION"
cd "$ROOT/src"
curl -fsSL -o libvorbis.tar.gz "https://downloads.xiph.org/releases/vorbis/libvorbis-${VORBIS_VERSION}.tar.gz"
tar xzf libvorbis.tar.gz
cd "libvorbis-$VORBIS_VERSION"
./configure --host=aarch64-linux-android --prefix="$PREFIX" --disable-shared --enable-static
make -j"$(nproc)"
make install

echo "==> libmp3lame $LAME_VERSION"
cd "$ROOT/src"
curl -fsSL -o lame.tar.gz "https://downloads.sourceforge.net/project/lame/lame/3.100/lame-${LAME_VERSION}.tar.gz"
tar xzf lame.tar.gz
cd "lame-$LAME_VERSION"
./configure --host=aarch64-linux-android --prefix="$PREFIX" --disable-shared --enable-static --disable-frontend --disable-decoder
make -j"$(nproc)"
make install

echo "==> Ensuring pkg-config files"
# LAME does not install a .pc file, and FFmpeg finds libmp3lame through
# pkg-config, so provide one pointing at our static build.
if [ ! -f "$PREFIX/lib/pkgconfig/lame.pc" ]; then
    cat > "$PREFIX/lib/pkgconfig/lame.pc" <<EOF
prefix=$PREFIX
exec_prefix=\${prefix}
libdir=\${prefix}/lib
includedir=\${prefix}/include
Name: lame
Description: LAME MP3 encoder
Version: $LAME_VERSION
Libs: -L\${libdir} -lmp3lame
Cflags: -I\${includedir}
EOF
fi
# Safety net: if the other libraries skipped their .pc files, write them.
for pc in ogg vorbis vorbisenc; do
    if [ ! -f "$PREFIX/lib/pkgconfig/$pc.pc" ]; then
        case "$pc" in
            ogg)      LIBS="-L\${libdir} -logg" ;;
            vorbis)   LIBS="-L\${libdir} -lvorbis -lvorbisenc -logg" ;;
            vorbisenc) LIBS="-L\${libdir} -lvorbisenc -logg" ;;
        esac
        cat > "$PREFIX/lib/pkgconfig/$pc.pc" <<EOF
prefix=$PREFIX
exec_prefix=\${prefix}
libdir=\${prefix}/lib
includedir=\${prefix}/include
Name: $pc
Description: $pc
Version: 1.0
Libs: $LIBS
Cflags: -I\${includedir}
EOF
    fi
done

echo "==> FFmpeg $FFMPEG_VERSION"
cd "$ROOT/src"
curl -fsSL -o ffmpeg.tar.gz "https://ffmpeg.org/releases/ffmpeg-${FFMPEG_VERSION}.tar.gz"
tar xzf ffmpeg.tar.gz
cd "ffmpeg-$FFMPEG_VERSION"
./configure \
    --target-os=android \
    --arch=aarch64 \
    --cpu=armv8-a \
    --enable-cross-compile \
    --cc="$CC" \
    --cxx="$CXX" \
    --ar="$AR" \
    --ranlib="$RANLIB" \
    --strip="$STRIP" \
    --sysroot="$SYSROOT" \
    --extra-cflags="-Os -fPIC -I$PREFIX/include" \
    --extra-ldflags="-L$PREFIX/lib" \
    --extra-libs="-lm" \
    --enable-static --disable-shared \
    --enable-ffmpeg --disable-ffplay --disable-ffprobe \
    --disable-doc --disable-debug --disable-network \
    --enable-gpl --enable-libmp3lame --enable-libvorbis
make -j"$(nproc)"
"$STRIP" -o "$ROOT/dist/ffmpeg" ffmpeg

echo "==> Done: $ROOT/dist/ffmpeg"
"$ROOT/dist/ffmpeg" -version | head -1
