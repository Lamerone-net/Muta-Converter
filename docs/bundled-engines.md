# Bundled Windows engines

Muta's Windows portable ZIP includes separate, unmodified conversion executables.
The lightweight setup detects existing programs and offers separate engine ZIPs
from the matching GitHub release. The build verifies pinned upstream SHA-256 digests;
setup checks an embedded SHA-256 for each downloaded or local archive before extraction.
Private engines are copied alongside Muta, without office/file-manager associations
or shortcuts. Normal copies can reuse installer-selected host programs, including
OpenOffice with its own Python/UNO runtime and reduced format coverage. Portable
copies always require private engines and never search the host PATH.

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
