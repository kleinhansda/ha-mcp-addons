# Netlify MCP: offizieller @netlify/mcp (stdio, Node) hinter mcp-auth-proxy.
# Das npm-Paket wird beim Bau aus package-lock.json installiert (feste Versionen und
# Prüfsummen aller Abhängigkeiten), nicht bei jedem Start per npx.
# Node 22, weil @netlify/mcp mindestens Node 20 verlangt.
# Die Versionen pflegt .github/workflows/update.yml (hier und in package.json).
FROM node:22-bookworm-slim

ARG BUILD_ARCH
ARG BUILD_VERSION

ARG PROXY_VERSION=2.12.0
ARG PROXY_SHA256_ARM64=c8f65dd51039b964d7967cd6a3096bbf8a741b22a52512fb170cf912aff365f1
ARG PROXY_SHA256_AMD64=f1acc0aed717ebc8da0f2e21b24ee9028ab2a13afd53473e2f6f196971a9133f

LABEL \
  io.hass.version="${BUILD_VERSION}" \
  io.hass.type="app" \
  io.hass.arch="${BUILD_ARCH}" \
  org.opencontainers.image.source="https://github.com/kleinhansda/ha-addons"

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

COPY package.json package-lock.json /opt/netlify-mcp/

RUN set -eu; \
  apt-get update; \
  apt-get install -y --no-install-recommends ca-certificates curl jq python3; \
  case "$(uname -m)" in \
    aarch64) P=arm64; PSUM="$PROXY_SHA256_ARM64" ;; \
    x86_64)  P=amd64; PSUM="$PROXY_SHA256_AMD64" ;; \
    *) echo "Nicht unterstützte Architektur: $(uname -m)" >&2; exit 1 ;; \
  esac; \
  cd /opt/netlify-mcp; \
  npm ci --omit=dev --no-audit --no-fund; \
  npm cache clean --force; \
  ln -s /opt/netlify-mcp/node_modules/.bin/netlify-mcp /usr/local/bin/netlify-mcp; \
  echo "@netlify/mcp $(node -p 'require("@netlify/mcp/package.json").version')" >> /usr/local/share/mcp-versions; \
  echo "node $(node --version)" >> /usr/local/share/mcp-versions; \
  curl -fsSL -o /usr/local/bin/mcp-auth-proxy \
    "https://github.com/sigbit/mcp-auth-proxy/releases/download/v$PROXY_VERSION/mcp-auth-proxy-linux-$P"; \
  echo "$PSUM  /usr/local/bin/mcp-auth-proxy" | sha256sum -c -; \
  chmod 755 /usr/local/bin/mcp-auth-proxy; \
  echo "mcp-auth-proxy $PROXY_VERSION" >> /usr/local/share/mcp-versions; \
  apt-get purge -y --auto-remove curl; \
  rm -rf /var/lib/apt/lists/*

COPY rootfs /
RUN chmod 755 /run.sh /usr/local/bin/mcp-selftest

CMD ["/run.sh"]
