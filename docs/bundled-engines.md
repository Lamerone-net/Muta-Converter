# Bundled Windows engines

Muta's Windows packages include separate, unmodified conversion executables.
The build verifies pinned upstream SHA-256 digests before extraction. The installer
copies these private engines alongside Muta; it does not install office/file-manager
applications, associations or shortcuts for them. Both installed and portable
copies prefer these engines. Portable copies never search the host PATH.

- LibreOffice 26.8.3: MPL 2.0 and third-party licenses. See the bundled LICENSE,
  CREDITS and license directory. Source: https://download.documentfoundation.org/libreoffice/src/26.8.3/
  Licensing: https://www.libreoffice.org/licenses/
- FFmpeg 9.1 essentials, built by Gyan Doshi: GPL v3. The bundled LICENSE and
  README.txt describe the build, enabled components and their versions.
  FFmpeg source revision: https://github.com/FFmpeg/FFmpeg/tree/74e4393595
  Build provider and component information: https://www.gyan.dev/ffmpeg/builds/
- 7-Zip 26.06: LGPL with the additional terms described in its bundled License.txt,
  including the unRAR restriction. Source: https://github.com/ip7z/7zip/releases/download/26.06/7z2606-src.tar.xz

Redistributors must provide the corresponding source and comply with the terms
of all included components, including FFmpeg's external libraries. Upstream source
links and build descriptions do not replace that obligation.

macOS and Linux engine bundles are not supplied by this Windows build script.
The application remains buildable on those systems using installed external engines.
