      - name: Patch CDVD, emulog.txt, USB, and Android PiP Console
        run: |
          python3 patch_armsx2.py
          python3 patch_usb.py
          python3 patch_fix_pip.py
          python3 patch_fix_dev9.py
