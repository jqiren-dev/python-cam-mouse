{ pkgs ? import <nixpkgs> {} }:

pkgs.mkShell {
  # Crea o usa la cartella .venv locale
  venvDir = "./.venv";

  buildInputs = [
    pkgs.python3
    pkgs.python3Packages.pip
    pkgs.python3Packages.venvShellHook
    pkgs.python3Packages.tkinter
    pkgs.python3Packages.pynput
    pkgs.python3Packages.xlib
    pkgs.tk
    pkgs.tcl

    # Librerie di sistema per OpenCV, GUI e Pynput
    pkgs.stdenv.cc.cc.lib
    pkgs.zlib
    pkgs.glib
    pkgs.libGL
    pkgs.xorg.libxcb
    pkgs.xorg.libX11
    pkgs.xorg.libXext
    pkgs.xorg.libSM
    pkgs.xorg.libICE
  ];

  postVenvCreation = ''
    unset SOURCE_DATE_EPOCH
    echo "Ambiente virtuale Python creato/aggiornato con successo!"
  '';

  shellHook = ''
    export LD_LIBRARY_PATH=${pkgs.lib.makeLibraryPath [
      pkgs.stdenv.cc.cc.lib
      pkgs.zlib
      pkgs.glib
      pkgs.libGL
      pkgs.xorg.libxcb
      pkgs.xorg.libX11
      pkgs.xorg.libXext
      pkgs.xorg.libSM
      pkgs.xorg.libICE
      pkgs.tk
      pkgs.tcl
    ]}:$LD_LIBRARY_PATH

    export TCL_LIBRARY="${pkgs.tcl}/lib/tcl${pkgs.tcl.version}"
    export TK_LIBRARY="${pkgs.tk}/lib/tk${pkgs.tk.version}"

    echo "Benvenuto nel Nix-shell aggiornato!"
  '';
}