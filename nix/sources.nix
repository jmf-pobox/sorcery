{ fetchzip }:
let
  # Match Dependencies.cmake, including the portable enum path for Clang tools.
  source = repo: rev: hash: fetchzip {
    url = "https://codeload.github.com/${repo}/tar.gz/${rev}";
    extension = "tar.gz";
    inherit hash;
  };
in {
  IMGUI = source "ocornut/imgui" "v1.92.8-docking" "sha256-zUTQaQ9SifwoHl7Z/+tkdpHMXpehCDGomkyF7Kj9LzE=";
  CEREAL = source "USCiLab/cereal" "22a1b369f39be918ca79206a83c4facd759f9105" "sha256-rV7TJtZ41i+4cWGcfBWfSNzhg11c4WG6uGV32k2XRLU=";
  SIMPLEINI = source "brofield/simpleini" "e260c3217bd37b3efc33767b6b7a49e38c1481e7" "sha256-ZlvDp2/NswRL0rwFCPj0frVhKNoMP3jTW7wYuuaj+r4=";
  STB = source "nothings/stb" "31c1ad37456438565541f4919958214b6e762fb4" "sha256-m2yNUlA37hDkKQVrQ+R8nufHfW/cXLnMo+n1X1Cyun0=";
  IMGUI_SPINNER = source "dalerank/imspinner" "ffe57a9cf741a92bdb6042cd4f8eb152b9c95b1d" "sha256-+CcG4fsCiZbSoyzLqHMug+959rIp9wwaHGKm8JJ8AYU=";
  IMGUI_SUGAR = source "mnesarco/imgui_sugar" "1092a7344cc528a533752fbccd69c270ad641e4f" "sha256-Ali/EfS1Nmbr06Pqg6uUb1De8Rm89CIaj98XuVVLDTM=";
  IMGUI_TOGGLE = source "cmdwtf/imgui_toggle" "2c178f5" "sha256-9JslqHg8a2jfZM9lbTB/KLKeTOHtpci1Jogbd48vXuw=";
  MAGIC_ENUM = source "Neargye/magic_enum" "e046b69a3736d314fad813e159b1c192eaef92cd" "sha256-P6fl/dcGOSE1lTJwZlimbvsTPelHwdQdZr18H4Zji20=";
}
