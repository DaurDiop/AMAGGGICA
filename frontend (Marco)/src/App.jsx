import { useEffect, useState } from "react";
import { isOffline, onOfflineChange } from "./lib/api.js";
import Check from "./pages/Check.jsx";
import Quiz from "./pages/Quiz.jsx";
import Dashboard from "./pages/Dashboard.jsx";

const PAGES = [
  ["/", "Controlla", Check],
  ["/allenati", "Allenati", Quiz],
  ["/aziende", "Aziende", Dashboard],
];


// Navigazione con l'hash (#/allenati): funziona anche aprendo il file senza server.
function useRoute() {
  const get = () => (location.hash.replace(/^#/, "") || "/").split("?")[0];
  const [route, setRoute] = useState(get);
  useEffect(() => {
    const on = () => { setRoute(get()); window.scrollTo(0, 0); };
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  return route;
}

export default function App() {
  const route = useRoute();
  const [offline, setOffline] = useState(isOffline());
  useEffect(() => onOfflineChange(setOffline), []);

  const [, , Page] = PAGES.find(([path]) => path === route) || PAGES[0];

  const nav = (cls) => (
    <nav className={cls} aria-label="Sezioni">
      {PAGES.map(([path, label]) => (
        <a key={path} href={"#" + path} aria-current={path === route ? "page" : undefined}>{label}</a>
      ))}
    </nav>
  );

  return (
    <>
      <header className="top">
        <a className="brand" href="#/">Non Abbocco<span>.</span></a>
        {nav("nav nav-top")}
      </header>
      {offline && <p className="mode" role="status">Server non raggiungibile: l'analisi avviene qui, sul tuo dispositivo.</p>}
      <main>
        <Page />
      </main>
      {nav("nav nav-bottom")}
    </>
  );
}
