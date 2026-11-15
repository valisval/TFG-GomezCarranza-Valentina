import { useCallback, useState } from "react";

/** Estado persistido en localStorage. Si el almacenamiento no esta disponible, funciona igual sin recordar. */
export default function useLocalStorage(key, initialValue) {
  const [value, setValue] = useState(() => {
    try {
      const stored = window.localStorage.getItem(key);
      return stored === null ? initialValue : JSON.parse(stored);
    } catch {
      return initialValue;
    }
  });

  const update = useCallback(
    (next) => {
      setValue((previous) => {
        const resolved = typeof next === "function" ? next(previous) : next;
        try {
          window.localStorage.setItem(key, JSON.stringify(resolved));
        } catch {
          // sin almacenamiento (modo privado, bloqueado): la preferencia dura solo la sesion
        }
        return resolved;
      });
    },
    [key]
  );

  return [value, update];
}
