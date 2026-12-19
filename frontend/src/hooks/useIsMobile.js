import { useEffect, useState } from 'react';

/** Matches the mobile breakpoint used in mobile.css (≤ 768 px). */
export const MOBILE_QUERY = '(max-width: 768px)';

export default function useIsMobile() {
  const get = () => (typeof window !== 'undefined' && window.matchMedia
    ? window.matchMedia(MOBILE_QUERY).matches
    : false);
  const [isMobile, setIsMobile] = useState(get);

  useEffect(() => {
    if (!window.matchMedia) return undefined;
    const mq = window.matchMedia(MOBILE_QUERY);
    const onChange = () => setIsMobile(mq.matches);
    onChange();
    mq.addEventListener?.('change', onChange);
    return () => mq.removeEventListener?.('change', onChange);
  }, []);

  return isMobile;
}

/**
 * Mobile navigation bus. The tab bar lives in AppHeader (present on every
 * signed-in page) while the conversation state lives in App; they talk through
 * one window event. From another page, AppHeader navigates to "/" and passes the
 * action in the router state, which App reads on arrival.
 * Actions: 'history' | 'new' | 'settings' | 'advanced' | 'council'.
 */
export const MOBILE_NAV_EVENT = 'adc:mobile-nav';

export function emitMobileNav(action) {
  window.dispatchEvent(new CustomEvent(MOBILE_NAV_EVENT, { detail: action }));
}
