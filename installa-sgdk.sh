#!/bin/sh
# Reinstalla SGDK + toolchain + Genesis Plus GX (headless) su Ubuntu 24.04. Serve root.
set -e
apt-get update && apt-get install -y gcc-m68k-linux-gnu binutils-m68k-linux-gnu cmake default-jre blender python3-numpy python3-pil
[ -d /home/user/sgdk ] || git clone --depth 1 https://github.com/Stephane-D/SGDK.git /home/user/sgdk
mkdir -p /opt/sgdk-bin; B=$(mktemp -d)
for t in sjasm bintos xgmtool; do cmake -S /home/user/sgdk/tools/$t -B $B/$t -DCMAKE_BUILD_TYPE=Release && cmake --build $B/$t -j4; done
cp $B/sjasm/sjasm $B/bintos/bintos /opt/sgdk-bin/; cp $B/xgmtool/xgmtool /home/user/sgdk/bin/
(cd /home/user/sgdk/tools/convsym && make && cp build/convsym /opt/sgdk-bin/)
cat > /opt/sgdk-bin/m68k-sgdk-gcc <<'W'
#!/bin/sh
exec m68k-linux-gnu-gcc -mstrict-align -fno-store-merging -fno-pie -fno-stack-protector -fno-asynchronous-unwind-tables "$@" -no-pie -Wl,--build-id=none -Wl,-z,noexecstack
W
chmod +x /opt/sgdk-bin/m68k-sgdk-gcc
cat > /opt/sgdk-env.sh <<'W'
export GDK=/home/user/sgdk
export PATH=/opt/sgdk-bin:$PATH
export PREFIX=m68k-linux-gnu-
export LIBGCC=$GDK/lib/libgcc.a
export CC=m68k-sgdk-gcc
W
. /opt/sgdk-env.sh && cd $GDK && make -f makelib.gen -j4 release
[ -d /opt/gpgx ] || git clone --depth 1 https://github.com/ekeeke/Genesis-Plus-GX.git /opt/gpgx
cd /opt/gpgx && make -f Makefile.libretro -j4
