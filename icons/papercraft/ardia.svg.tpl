<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
  <title>Ardia</title>
  <desc>Ardia's hills and rising sun inside a parchment-style tile in the active Omarchy theme's colors.</desc>
  <defs>
    <clipPath id="ardia-tile">
      <rect x="44" y="40" width="424" height="424" rx="92"/>
    </clipPath>
    <linearGradient id="ardia-sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{{ icon_paper }}"/>
      <stop offset="1" stop-color="{{ icon_paper }}" stop-opacity="0.92"/>
    </linearGradient>
    <linearGradient id="ardia-hill-front" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{{ icon_main }}"/>
      <stop offset="1" stop-color="{{ icon_shadow }}"/>
    </linearGradient>
  </defs>
  <!-- Hard tile shadow -->
  <rect x="44" y="54" width="424" height="424" rx="92" fill="{{ icon_shadow }}"/>
  <!-- Tile face -->
  <rect x="44" y="40" width="424" height="424" rx="92" fill="url(#ardia-sky)"/>
  <g clip-path="url(#ardia-tile)">
    <!-- Rising sun -->
    <circle cx="322" cy="194" r="56" fill="{{ icon_mark }}"/>
    <!-- Back hill -->
    <path d="M24 316 C112 218, 224 226, 306 294 C368 344, 434 312, 488 286 L488 480 L24 480 Z" fill="{{ icon_main }}" fill-opacity="0.62"/>
    <!-- Front hill -->
    <path d="M24 348 C108 320, 174 362, 246 312 C320 260, 408 258, 488 326 L488 480 L24 480 Z" fill="url(#ardia-hill-front)"/>
  </g>
  <!-- Tile border -->
  <rect x="44" y="40" width="424" height="424" rx="92" fill="none" stroke="{{ icon_edge }}" stroke-width="6"/>
</svg>
