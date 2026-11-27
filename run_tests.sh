#!/bin/sh
# Emulator tests on the image build.py made (needs: pip install unicorn capstone).
#   WORK=work sh run_tests.sh
set -e
WORK=${WORK:-work}; export WORK
python3 arm/tests/dump_params.py "$WORK/stock.bin" "$WORK/params.txt"
python3 arm/emu_boot.py "$WORK/six6_appli.bin" "$WORK/six6.bin"
( cd arm && python3 tests/test_six_ctl.py | tail -4 )
( cd arm && python3 tests/test_ka6.py | grep "N=4" )
( cd arm && python3 tests/test_e2e.py | grep "voices used" )
