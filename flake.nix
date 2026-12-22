{
  description = "Sorcery Linux and Apple Silicon development and verification";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-darwin" ];
      perSystem = system:
      let
      pkgs = nixpkgs.legacyPackages.${system};
      inherit (pkgs) lib;
      darwin = pkgs.stdenv.hostPlatform.isDarwin;
      stdenv = if darwin then pkgs.stdenv else pkgs.gcc16Stdenv;
      sources = import ./nix/sources.nix { inherit (pkgs) fetchzip; };
      # Nixpkgs' GLEW config sets a Windows import library on Linux. Use FindGLEW instead.
      flags = [
        "-DCMAKE_IGNORE_PATH=${pkgs.glew.dev}/lib/cmake/glew"
        "-DSORCERY_RULE_TESTS=ON"
        "-DCatch2_DIR=${pkgs.catch2_3}/lib/cmake/Catch2"
      ]
        ++ lib.mapAttrsToList (name: path: "-DFETCHCONTENT_SOURCE_DIR_${name}=${path}") sources;
      nativeBuildInputs = with pkgs; [ cmake ninja pkg-config ];
      buildInputs = with pkgs; [ SDL2 ] ++ lib.optionals (!darwin) [ libx11 libGL ]
        ++ [ glew freetype glm jsoncpp ] ++ lib.optionals (!darwin) [ libuuid elfutils ] ++ [ ffmpeg_6 ]
        # ComponentStore uses floating-point std::from_chars, available from macOS 26.
        ++ lib.optionals darwin [ apple-sdk_26 (darwinMinVersionHook "26.0") ];
      tools = with pkgs; [
        git git-lfs jq llvmPackages_22.clang-tools cppcheck python3 uv
      ] ++ lib.optionals (!darwin) [
        include-what-you-use gdb valgrind doxygen mesa-demos xvfb-run xorg-server xauth xdotool imagemagick gcovr lcov
      ];
      app = name: {
        type = "app";
        meta.description = "Sorcery development: ${name}";
        program = "${pkgs.writeShellScript "sorcery-${name}" ''
          exec nix develop . --command sorcery-dev ${name} "$@"
        ''}";
      };
    in {
      devShells.default = (pkgs.mkShell.override { inherit stdenv; }) {
        inherit buildInputs;
        nativeBuildInputs = nativeBuildInputs ++ tools ++ [
          (pkgs.writeShellScriptBin "sorcery-dev" ''
            set -eu
            cd "$(git rev-parse --show-toplevel)"
            exec uv run --frozen sorcery-test "$@"
          '')
        ];
        SORCERY_CMAKE_FLAGS = lib.concatStringsSep " " flags;
        UV_PYTHON = "${pkgs.python3}/bin/python3";
        UV_PYTHON_DOWNLOADS = "never";
        shellHook = if darwin then ''
          export CC=clang CXX=clang++
        '' else ''
          export SORCERY_SDL3_LIB=${lib.getLib pkgs.sdl3}/lib
          unset CPATH CPLUS_INCLUDE_PATH C_INCLUDE_PATH LIBRARY_PATH CMAKE_PREFIX_PATH
          export PATH=$(printf '%s' "$PATH" | tr ':' '\n' | grep -v '/linuxbrew/' | paste -sd:)
          export CC=gcc CXX=g++
          export __EGL_VENDOR_LIBRARY_FILENAMES=${pkgs.mesa}/share/glvnd/egl_vendor.d/50_mesa.json
          export LIBGL_DRIVERS_PATH=${pkgs.mesa}/lib/dri
          export LD_LIBRARY_PATH=${pkgs.mesa}/lib
        '';
      };

      apps = lib.genAttrs ([
        "architecture" "goal" "automation" "properties" "startup" "menu" "saves" "level-seven" "scenario"
        "build" "test" "verify" "play" "lint" "quality" "index" "unit" "component" "integration" "sanitize" "smoke" "rewards" "chests"
      ] ++ lib.optionals (!darwin) [
        "coverage" "gameplay" "visual" "compare" "stress" "verify-all" "replay"
      ]) app // lib.optionalAttrs (!darwin) {
        changed-coverage = {
          type = "app";
          meta.description = "Measure changed C++ and Python lines against a Git revision";
          program = "${pkgs.writeShellScript "sorcery-changed-coverage" ''
            exec nix develop . -c bash nix/changed-coverage.sh "$@"
          ''}";
        };
      };

      checks.sorcery = stdenv.mkDerivation {
        name = "sorcery-tests";
        src = lib.fileset.toSource {
          root = ./.;
          fileset = lib.fileset.unions [
            ./CMakeLists.txt ./Dependencies.cmake ./cmake ./inc ./src ./tests ./automation/src
            ./scenarios/parties ./cfg ./dat ./doc ./gfx ./sav ./sfx ./vfx
          ];
        };
        cmakeBuildType = "Debug";
        inherit nativeBuildInputs buildInputs;
        cmakeFlags = flags ++ [ "-DSORCERY_BUILD_TESTS=ON" "-DSORCERY_GUI_PROBES=ON" ]
          ++ lib.optional (self ? rev) "-DSORCERY_SOURCE_REVISION=${self.rev}";
        doCheck = true;
        checkPhase = let
          python = pkgs.python3.withPackages (ps: [ ps.pydantic ]);
        in ''
          runHook preCheck
          PYTHONPATH="$src/automation/src" ${python}/bin/python -m sorcery_test.adapters.offline
          runHook postCheck
        '';
        installPhase = "install -Dm644 test.xml $out/test.xml";
      };
    };
    in nixpkgs.lib.genAttrs [ "devShells" "apps" "checks" ]
      (output: nixpkgs.lib.genAttrs systems (system: (perSystem system).${output}));
}
