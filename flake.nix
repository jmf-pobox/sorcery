{
  description = "Sorcery Linux development and verification";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};
      inherit (pkgs) lib gcc16Stdenv;
      sources = import ./nix/sources.nix { inherit (pkgs) fetchzip; };
      # Nixpkgs' GLEW config sets a Windows import library on Linux. Use FindGLEW instead.
      flags = [
        "-DCMAKE_IGNORE_PATH=${pkgs.glew.dev}/lib/cmake/glew"
        "-DSORCERY_RULE_TESTS=ON"
        "-DCatch2_DIR=${pkgs.catch2_3}/lib/cmake/Catch2"
      ]
        ++ lib.mapAttrsToList (name: path: "-DFETCHCONTENT_SOURCE_DIR_${name}=${path}") sources;
      nativeBuildInputs = with pkgs; [ cmake ninja pkg-config ];
      buildInputs = with pkgs; [ SDL2 libx11 libGL glew freetype glm jsoncpp libuuid elfutils ffmpeg_6 ];
      tools = with pkgs; [
        git git-lfs llvmPackages_22.clang-tools cppcheck include-what-you-use
        gdb valgrind doxygen mesa-demos xvfb-run xdotool imagemagick gcovr lcov python3
      ];
      app = name: {
        type = "app";
        meta.description = "Sorcery development: ${name}";
        program = "${pkgs.writeShellScript "sorcery-${name}" ''
          exec nix develop . --command sorcery-dev ${name} "$@"
        ''}";
      };
    in {
      devShells.${system}.default = (pkgs.mkShell.override { stdenv = gcc16Stdenv; }) {
        inherit buildInputs;
        nativeBuildInputs = nativeBuildInputs ++ tools ++ [
          (pkgs.writeShellScriptBin "sorcery-dev" (builtins.readFile ./nix/dev.sh))
        ];
        SORCERY_CMAKE_FLAGS = lib.concatStringsSep " " flags;
        SORCERY_SDL3_LIB = "${lib.getLib pkgs.sdl3}/lib";
        shellHook = ''
          unset CPATH CPLUS_INCLUDE_PATH C_INCLUDE_PATH LIBRARY_PATH CMAKE_PREFIX_PATH
          export PATH=$(printf '%s' "$PATH" | tr ':' '\n' | grep -v '/linuxbrew/' | paste -sd:)
          export CC=gcc CXX=g++
          export __EGL_VENDOR_LIBRARY_FILENAMES=${pkgs.mesa}/share/glvnd/egl_vendor.d/50_mesa.json
          export LIBGL_DRIVERS_PATH=${pkgs.mesa}/lib/dri
          export LD_LIBRARY_PATH=${pkgs.mesa}/lib
        '';
      };

      apps.${system} = lib.genAttrs [
        "build" "test" "verify" "play" "lint" "quality" "index" "smoke"
        "unit" "component" "integration" "coverage" "gameplay" "visual" "sanitize" "stress" "verify-all"
      ] app;

      checks.${system}.sorcery = gcc16Stdenv.mkDerivation {
        name = "sorcery-tests";
        src = lib.fileset.toSource {
          root = ./.;
          fileset = lib.fileset.unions [
            ./CMakeLists.txt ./Dependencies.cmake ./cmake ./inc ./src ./tests
            ./cfg ./dat ./doc ./gfx ./sav ./sfx ./vfx
          ];
        };
        cmakeBuildType = "Debug";
        inherit nativeBuildInputs buildInputs;
        cmakeFlags = flags ++ [ "-DSORCERY_BUILD_TESTS=ON" ];
        doCheck = true;
        checkPhase = "ctest --no-tests=error --output-on-failure";
        installPhase = "touch $out";
      };
    };
}
