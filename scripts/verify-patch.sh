#!/usr/bin/env bash
set -euo pipefail

UPSTREAM_DIR="${1:-upstream}"
PATCH_FILE="${2:-custom/custom-ui-v1.7.1.patch}"

if [[ ! -d "$UPSTREAM_DIR/.git" ]]; then
  echo "ERROR: upstream git checkout not found: $UPSTREAM_DIR" >&2
  exit 2
fi
if [[ ! -f "$PATCH_FILE" ]]; then
  echo "ERROR: patch not found: $PATCH_FILE" >&2
  exit 2
fi

UPSTREAM_DIR="$(cd "$UPSTREAM_DIR" && pwd)"
PATCH_FILE="$(cd "$(dirname "$PATCH_FILE")" && pwd)/$(basename "$PATCH_FILE")"
AUTOMATION_ROOT="$(cd "$(dirname "$PATCH_FILE")/.." && pwd)"
CSS_FILE="$AUTOMATION_ROOT/custom/custom-ui-v1.7.1.css"
CSS_V19_FILE="$AUTOMATION_ROOT/custom/custom-ui-v1.9.css"
CSS_V191_FILE="$AUTOMATION_ROOT/custom/custom-ui-v1.9.1.css"
VIDEO_SCRIPT="$AUTOMATION_ROOT/scripts/apply-videocard-customization.py"
SEARCH_SCRIPT="$AUTOMATION_ROOT/scripts/apply-search-customization.py"
SEARCH_WELCOME_SCRIPT="$AUTOMATION_ROOT/scripts/apply-search-empty-state.py"
SEARCH_WELCOME_CSS="$AUTOMATION_ROOT/custom/search-empty-state.css"
SIDEBAR_SCRIPT="$AUTOMATION_ROOT/scripts/apply-sidebar-customization.py"
COVERAGE_SCRIPT="$AUTOMATION_ROOT/scripts/apply-search-coverage.py"
CMS_MP4_SCRIPT="$AUTOMATION_ROOT/scripts/apply-cms-mp4-support.py"
CMS_DETAIL_GUARD_SCRIPT="$AUTOMATION_ROOT/scripts/apply-cms-detail-guard.py"
QUALITY_SCRIPT="$AUTOMATION_ROOT/scripts/apply-playback-quality.py"
HLS_RENDITION_SCRIPT="$AUTOMATION_ROOT/scripts/apply-hls-rendition-proxy.py"
ADULT_HOME_SCRIPT="$AUTOMATION_ROOT/scripts/apply-adult-home-customization.py"
ADULT_NAV_SCRIPT="$AUTOMATION_ROOT/scripts/apply-adult-navigation.py"
USER_HOME_SCRIPT="$AUTOMATION_ROOT/scripts/apply-user-home-settings.py"
ADULT_SEARCH_SCRIPT="$AUTOMATION_ROOT/scripts/apply-adult-search-isolation.py"
SMART_VOLUME_SCRIPT="$AUTOMATION_ROOT/scripts/apply-smart-volume.py"
ADMIN_SCRIPT="$AUTOMATION_ROOT/scripts/apply-admin-customization.py"
SHELL_SCRIPT="$AUTOMATION_ROOT/scripts/apply-shell-customization.py"
HOME_POLISH_SCRIPT="$AUTOMATION_ROOT/scripts/apply-home-polish.py"
CINEMA_HOME_SCRIPT="$AUTOMATION_ROOT/scripts/apply-cinematic-home.py"
SOURCE_PROVENANCE_SCRIPT="$AUTOMATION_ROOT/scripts/apply-source-provenance.py"
CINEMA_HOME_CSS="$AUTOMATION_ROOT/custom/cinematic-home-v2.5.css"
ADULT_LIBRARY_SCRIPT="$AUTOMATION_ROOT/scripts/apply-adult-library-ui.py"
ADULT_LIBRARY_CSS="$AUTOMATION_ROOT/custom/adult-library.css"
OVERLAY_DIR="$AUTOMATION_ROOT/custom/overlays"

[[ -f "$CSS_FILE" ]] || { echo "ERROR: missing $CSS_FILE" >&2; exit 2; }
[[ -f "$CSS_V19_FILE" ]] || { echo "ERROR: missing $CSS_V19_FILE" >&2; exit 2; }
[[ -f "$CSS_V191_FILE" ]] || { echo "ERROR: missing $CSS_V191_FILE" >&2; exit 2; }
[[ -f "$VIDEO_SCRIPT" ]] || { echo "ERROR: missing $VIDEO_SCRIPT" >&2; exit 2; }
[[ -f "$SEARCH_SCRIPT" ]] || { echo "ERROR: missing $SEARCH_SCRIPT" >&2; exit 2; }
[[ -f "$SEARCH_WELCOME_SCRIPT" ]] || { echo "ERROR: missing $SEARCH_WELCOME_SCRIPT" >&2; exit 2; }
[[ -f "$SEARCH_WELCOME_CSS" ]] || { echo "ERROR: missing $SEARCH_WELCOME_CSS" >&2; exit 2; }
[[ -f "$SIDEBAR_SCRIPT" ]] || { echo "ERROR: missing $SIDEBAR_SCRIPT" >&2; exit 2; }
[[ -f "$COVERAGE_SCRIPT" ]] || { echo "ERROR: missing $COVERAGE_SCRIPT" >&2; exit 2; }
[[ -f "$CMS_MP4_SCRIPT" ]] || { echo "ERROR: missing $CMS_MP4_SCRIPT" >&2; exit 2; }
[[ -f "$CMS_DETAIL_GUARD_SCRIPT" ]] || { echo "ERROR: missing $CMS_DETAIL_GUARD_SCRIPT" >&2; exit 2; }
[[ -f "$QUALITY_SCRIPT" ]] || { echo "ERROR: missing $QUALITY_SCRIPT" >&2; exit 2; }
[[ -f "$OVERLAY_DIR/src/lib/playback-frame-ledger.mjs" ]] || { echo 'ERROR: missing frame ledger' >&2; exit 2; }
[[ -f "$OVERLAY_DIR/src/lib/playback-frame-ledger.d.mts" ]] || { echo 'ERROR: missing frame ledger types' >&2; exit 2; }
[[ -f "$OVERLAY_DIR/src/lib/playback-performance-evidence.mjs" ]] || { echo 'ERROR: missing V5 evidence helper' >&2; exit 2; }
[[ -f "$OVERLAY_DIR/src/lib/playback-performance-evidence.d.mts" ]] || { echo 'ERROR: missing V5 evidence types' >&2; exit 2; }
[[ -f "$HLS_RENDITION_SCRIPT" ]] || { echo "ERROR: missing $HLS_RENDITION_SCRIPT" >&2; exit 2; }
[[ -f "$ADULT_HOME_SCRIPT" ]] || { echo "ERROR: missing $ADULT_HOME_SCRIPT" >&2; exit 2; }
[[ -f "$ADULT_NAV_SCRIPT" ]] || { echo "ERROR: missing $ADULT_NAV_SCRIPT" >&2; exit 2; }
[[ -f "$USER_HOME_SCRIPT" ]] || { echo "ERROR: missing $USER_HOME_SCRIPT" >&2; exit 2; }
[[ -f "$ADULT_SEARCH_SCRIPT" ]] || { echo "ERROR: missing $ADULT_SEARCH_SCRIPT" >&2; exit 2; }
[[ -f "$SMART_VOLUME_SCRIPT" ]] || { echo "ERROR: missing $SMART_VOLUME_SCRIPT" >&2; exit 2; }
[[ -f "$ADMIN_SCRIPT" ]] || { echo "ERROR: missing $ADMIN_SCRIPT" >&2; exit 2; }
[[ -f "$SHELL_SCRIPT" ]] || { echo "ERROR: missing $SHELL_SCRIPT" >&2; exit 2; }
[[ -f "$HOME_POLISH_SCRIPT" ]] || { echo "ERROR: missing $HOME_POLISH_SCRIPT" >&2; exit 2; }
[[ -f "$CINEMA_HOME_SCRIPT" ]] || { echo "ERROR: missing $CINEMA_HOME_SCRIPT" >&2; exit 2; }
[[ -f "$SOURCE_PROVENANCE_SCRIPT" ]] || { echo "ERROR: missing $SOURCE_PROVENANCE_SCRIPT" >&2; exit 2; }
[[ -f "$CINEMA_HOME_CSS" ]] || { echo "ERROR: missing $CINEMA_HOME_CSS" >&2; exit 2; }
[[ -f "$ADULT_LIBRARY_SCRIPT" ]] || { echo "ERROR: missing $ADULT_LIBRARY_SCRIPT" >&2; exit 2; }
[[ -f "$ADULT_LIBRARY_CSS" ]] || { echo "ERROR: missing $ADULT_LIBRARY_CSS" >&2; exit 2; }
[[ -d "$OVERLAY_DIR" ]] || { echo "ERROR: missing $OVERLAY_DIR" >&2; exit 2; }

echo "Checking NAS maintenance and updater script syntax..."
python3 -m py_compile "$AUTOMATION_ROOT/nas/moontv_source_maintenance.py"
sh -n "$AUTOMATION_ROOT/nas/update-moontv.sh"
sh -n "$AUTOMATION_ROOT/nas/update-now.sh"
sh -n "$AUTOMATION_ROOT/nas/status.sh"
sh -n "$AUTOMATION_ROOT/nas/backup-kvrocks.sh"
sh -n "$AUTOMATION_ROOT/nas/test-kvrocks-backup.sh"
grep -q 'REGISTRY_PROXY_MODE' "$AUTOMATION_ROOT/nas/update-moontv.sh"
grep -Fq 'helper_name="moontv-skopeo-pull-$(date +%s)"' "$AUTOMATION_ROOT/nas/update-moontv.sh"
grep -q 'SKOPEO_PROXY_PULL_TIMEOUT_SECONDS' "$AUTOMATION_ROOT/nas/update-moontv.sh"
grep -q 'SKOPEO_DIRECT_PULL_TIMEOUT_SECONDS' "$AUTOMATION_ROOT/nas/update-moontv.sh"
grep -q 'Registry proxy test:' "$AUTOMATION_ROOT/nas/status.sh"

cd "$UPSTREAM_DIR"
git reset --hard HEAD
git clean -fdx

echo "Applying structural custom UI patch..."

if git apply --3way --index "$PATCH_FILE"; then
  echo "Structural patch applied with git 3-way."
else
  echo "3-way apply was unavailable or failed; trying a strict direct apply..."
  git reset --hard HEAD
  git clean -fdx
  if git apply --check "$PATCH_FILE"; then
    git apply --index "$PATCH_FILE"
    echo "Structural patch applied directly."
  else
    echo "ERROR: structural custom patch no longer applies cleanly to this upstream revision." >&2
    echo "The workflow will stop here and will NOT publish a new stable image." >&2
    exit 20
  fi
fi

if grep -RIl --exclude-dir=.git '^<<<<<<< ' . >/dev/null 2>&1; then
  echo "ERROR: conflict markers detected after structural patch application." >&2
  exit 21
fi

echo "Applying validated admin content CSS hook..."
python3 "$ADMIN_SCRIPT" src/app/admin/page.tsx

echo "Applying semantic shell hooks..."
python3 "$SHELL_SCRIPT" .

echo "Appending versioned custom CSS without relying on upstream globals.css line numbers..."
if ! grep -q 'MoonTVPlus Custom UI V1.7 Desktop Focus' src/app/globals.css; then
  printf '\n\n' >> src/app/globals.css
  cat "$CSS_FILE" >> src/app/globals.css
fi

echo "Appending V1.9 desktop polish stylesheet..."
if ! grep -q 'MoonTVPlus Custom UI V1.9' src/app/globals.css; then
  printf '\n\n' >> src/app/globals.css
  cat "$CSS_V19_FILE" >> src/app/globals.css
fi

echo "Appending V1.9.1 screenshot-calibrated polish..."
if ! grep -q 'MoonTVPlus Custom UI V1.9.1' src/app/globals.css; then
  printf '\n\n' >> src/app/globals.css
  cat "$CSS_V191_FILE" >> src/app/globals.css
fi

echo "Applying semantic VideoCard class hooks..."
python3 "$VIDEO_SCRIPT" src/components/VideoCard.tsx

echo "Applying semantic search page hooks..."
if [[ -f src/components/SearchPageClient.tsx ]]; then
  SEARCH_TARGET=src/components/SearchPageClient.tsx
else
  SEARCH_TARGET=src/app/search/page.tsx
fi
python3 "$SEARCH_SCRIPT" "$SEARCH_TARGET"
python3 "$SEARCH_WELCOME_SCRIPT" "$SEARCH_TARGET"
if ! grep -q "MoonTVPlus Search Landing" src/app/globals.css; then
  printf '\n\n' >> src/app/globals.css
  cat "$SEARCH_WELCOME_CSS" >> src/app/globals.css
fi

echo "Applying semantic Sidebar hooks..."
python3 "$SIDEBAR_SCRIPT" src/components/Sidebar.tsx

echo "Applying coverage-oriented downstream search compatibility..."
python3 "$COVERAGE_SCRIPT" src/lib/downstream.ts
python3 "$CMS_MP4_SCRIPT" src/lib/downstream.ts
python3 "$CMS_DETAIL_GUARD_SCRIPT" .

echo "Applying five-row home layout + adult aggregation hooks..."
python3 "$ADULT_HOME_SCRIPT" src/app/page.tsx

echo "Applying V1.9 homepage semantic hooks..."
python3 "$HOME_POLISH_SCRIPT" src/app/page.tsx

echo "Applying V2.1 cinematic desktop homepage..."
python3 "$CINEMA_HOME_SCRIPT" src/app/page.tsx
if ! grep -q "MoonTVPlus Editorial Home V2.5" src/app/globals.css; then
  printf '\n\n' >> src/app/globals.css
  cat "$CINEMA_HOME_CSS" >> src/app/globals.css
fi

echo "Applying adult navigation + special-source context preservation..."
python3 "$ADULT_NAV_SCRIPT" .

echo "Aligning UserMenu homepage settings..."
python3 "$USER_HOME_SCRIPT" src/components/UserMenu.tsx

echo "Applying adult special-source search isolation..."
python3 "$ADULT_SEARCH_SCRIPT" .

echo "Applying smart volume normalization..."
python3 "$SMART_VOLUME_SCRIPT" .

echo "Applying source-isolated adult library layout..."
python3 "$ADULT_LIBRARY_SCRIPT" src/app/source-search/page.tsx
if ! grep -q 'Adult source library: desktop-first' src/app/globals.css; then
  printf '\n\n' >> src/app/globals.css
  cat "$ADULT_LIBRARY_CSS" >> src/app/globals.css
fi

echo "Applying custom overlay files..."
cp -a "$OVERLAY_DIR/." .

echo "Adding source-reported CMS dates without touching source permission boundaries..."
python3 "$SOURCE_PROVENANCE_SCRIPT" .

echo "Suppressing unclassified playback error recommendations..."
python3 "$AUTOMATION_ROOT/scripts/apply-play-error-isolation.py" src/app/play/page.tsx

echo "Adding read-only playback quality panel..."
test -f src/components/PlaybackQualityPanel.tsx
python3 "$QUALITY_SCRIPT" src/app/play/page.tsx

echo "Repairing authenticated HLS alternate rendition URL rewriting..."
python3 "$HLS_RENDITION_SCRIPT" src/app/api/proxy/vod/m3u8/route.ts

git add src/components/UpdateNotification.tsx
git add src/app/api/source-search/videos/route.ts src/lib/types.ts src/app/api/source-detail/route.ts src/components/PlaybackQualityPanel.tsx src/app/api/proxy/vod/m3u8/route.ts
git add   src/app/source-search/page.tsx   src/components/MobileHeader.tsx   src/components/PageLayout.tsx   src/app/globals.css   src/components/VideoCard.tsx   "$SEARCH_TARGET"   src/components/Sidebar.tsx   src/components/UserMenu.tsx   src/app/play/page.tsx   src/lib/downstream.ts   src/lib/special-source.client.ts   src/app/page.tsx   src/app/under/page.tsx   src/app/api/adult/home/route.ts   src/app/api/search/route.ts   src/app/api/search/ws/route.ts

test -f Dockerfile.preview
grep -q 'mobile-header' src/components/MobileHeader.tsx
grep -q 'mobile-logo' src/components/MobileHeader.tsx
grep -q 'moontv-admin-tab-content' src/app/admin/page.tsx
grep -q 'moontv-shell' src/components/PageLayout.tsx
grep -q 'desktop-top-actions' src/components/PageLayout.tsx
grep -q '<UserMenu desktopBridge />' src/components/PageLayout.tsx
grep -q 'MoonTVPlus Custom UI V1.7 Desktop Focus' src/app/globals.css
grep -q 'MoonTVPlus Custom UI V1.7.1 Detail Grid Hotfix' src/app/globals.css
grep -q 'MoonTVPlus Custom UI V1.9' src/app/globals.css
grep -q 'MoonTVPlus Custom UI V1.9.1' src/app/globals.css
grep -q 'media-card-rating' src/components/VideoCard.tsx
grep -q 'media-card-title' src/components/VideoCard.tsx
grep -q 'moontv-search-input' "$SEARCH_TARGET"
grep -q 'moontv-search-welcome' "$SEARCH_TARGET"
grep -Fq 'searchBase !== SPECIAL_SOURCE_PATH' "$SEARCH_TARGET"
grep -q 'MoonTVPlus Search Landing' src/app/globals.css
grep -Fq "href: '/source-search?special=1'" src/components/Sidebar.tsx
grep -q 'adult-library-grid' src/app/source-search/page.tsx
grep -Fq 'sourceReportedDay: sourceReportedDay(item.vod_time)' src/app/api/source-search/videos/route.ts
grep -Fq 'sourceReportedDay?: string' src/lib/types.ts
grep -Fq '源站标注：{item.sourceReportedDay}' src/app/source-search/page.tsx
grep -q 'Adult source library: desktop-first' src/app/globals.css
grep -Fq "data-cinema-version='v2.5-editorial-home'" src/app/page.tsx
grep -q 'cinema-topbar-search' src/app/page.tsx
grep -Fq "action='/search' method='get'" src/app/page.tsx
grep -Fq "name='q'" src/app/page.tsx
grep -Fq "type='submit'" src/app/page.tsx
if grep -Fq "href='/search' className='cinema-topbar-search'" src/app/page.tsx; then
  echo "ERROR: homepage search must be a form, not a navigation-only link." >&2
  exit 23
fi
grep -q 'cinema-source-link' src/app/page.tsx
if grep -q 'cinema-channel-nav\|cinema-discovery-bar\|cinema-topbar-links' src/app/page.tsx; then
  echo "ERROR: homepage has duplicate discovery/navigation rows." >&2
  exit 22
fi
grep -q 'cinema-home-content' src/app/page.tsx
for lane in cinema-lane-feature cinema-lane-anime cinema-lane-series cinema-lane-variety; do
  grep -q "$lane" src/app/page.tsx || { echo "ERROR: missing editorial section $lane" >&2; exit 24; }
done
if grep -q 'MoonTVPlus Cinematic Home V2.1' src/app/globals.css; then
  echo "ERROR: legacy cinematic CSS still layered into editorial homepage." >&2
  exit 24
fi
grep -q 'MoonTVPlus Editorial Home V2.5' src/app/globals.css
grep -q 'pro-sidebar-personal' src/components/Sidebar.tsx
grep -q 'pro-sidebar-offset' src/components/Sidebar.tsx
grep -q 'MoonTV Custom Coverage Search' src/lib/downstream.ts
grep -Fq 'CMS 详情 ID 不匹配' src/lib/downstream.ts
grep -Fq "'Cache-Control': 'private, no-store, max-age=0'" src/app/api/source-detail/route.ts
grep -Fq '/\.(?:m3u8|mp4)(?:[?#].*)?$/i.test(episodeTitleUrl[1])' src/lib/downstream.ts
grep -Fq 'searchPlayData.length === 0' src/lib/downstream.ts
grep -q "case 'hotAdult':" src/app/page.tsx
grep -q "case 'hotAnime':" src/app/page.tsx
grep -q "home-section-adult" src/app/page.tsx
grep -q "home-section-movie" src/app/page.tsx
grep -q "label: '成人'" src/components/Sidebar.tsx
grep -q "id: 'hotAdult', name: '热门成人'" src/components/UserMenu.tsx
grep -q 'recognize explicit special-source play links' src/lib/special-source.client.ts
grep -q "getAvailableApiSites(" src/app/api/adult/home/route.ts
grep -q "SearchPageClient searchBase='/under'" src/app/under/page.tsx
grep -q 'if (!specialOnly && !config.SiteConfig.DisableYellowFilter)' src/app/api/search/route.ts
grep -q 'if (!specialOnly && !config.SiteConfig.DisableYellowFilter)' src/app/api/search/ws/route.ts
grep -q 'MoonTV Custom Smart Volume V1.8.1' src/app/play/page.tsx
grep -Fq '<PlaybackQualityPanel' src/app/play/page.tsx
grep -Fq "data-playback-quality='v5'" src/components/PlaybackQualityPanel.tsx
grep -Fq "line.startsWith('#EXT-X-MEDIA:')" src/app/api/proxy/vod/m3u8/route.ts
grep -Fq 'function rewriteRenditionUri(' src/app/api/proxy/vod/m3u8/route.ts
if grep -Fq 'fetch(' src/components/PlaybackQualityPanel.tsx; then
  echo 'ERROR: quality panel must not fetch arbitrary video URLs' >&2
  exit 25
fi
grep -q "name: 'smart-volume'" src/app/play/page.tsx
grep -q "createDynamicsCompressor()" src/app/play/page.tsx
grep -q "智能音量均衡" src/components/UserMenu.tsx
grep -q "smartVolumeMode" src/components/UserMenu.tsx

git diff --cached --check

# Pin pnpm to package.json packageManager instead of floating "latest".
PNPM_VERSION="$(python3 - <<'PY'
import json
with open("package.json", "r", encoding="utf-8") as f:
    p = json.load(f).get("packageManager", "")
if not p.startswith("pnpm@"):
    raise SystemExit("packageManager does not contain a pnpm version")
print(p.split("@", 1)[1])
PY
)"
sed -i "s/pnpm@latest/pnpm@${PNPM_VERSION}/g" Dockerfile.preview
git add Dockerfile.preview

git diff --cached --check

echo "Patch verification passed."
echo "Pinned pnpm: ${PNPM_VERSION}"
