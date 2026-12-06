import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "somewhere.fm",
    short_name: "somewhere",
    description: "someone, somewhere, listens like you.",
    start_url: "/",
    display: "standalone",
    background_color: "#F8F8F4",
    theme_color: "#F8F8F4",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
