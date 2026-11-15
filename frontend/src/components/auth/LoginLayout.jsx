import { Check } from "lucide-react";

import HeroImage from "../ui/HeroImage.jsx";

/**
 * Login: panel de marca (solo imagen) a la izquierda y formulario a la derecha.
 * Por debajo de 900px queda solo el formulario.
 */
export default function LoginLayout({ children }) {
  return (
    <div className="grid min-h-screen w-full bg-white min-[900px]:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
      <HeroImage name="login-hero" className="m-4 mr-0 hidden rounded-[24px] min-[900px]:block" />

      <div className="flex flex-col px-[clamp(20px,5vw,64px)] py-8">
        <div className="flex items-center gap-[11px]">
          <span className="flex h-[38px] w-[38px] items-center justify-center rounded-control bg-prussian text-ice">
            <Check size={20} strokeWidth={2.6} aria-hidden="true" />
          </span>
          <span className="font-display text-[21px] font-bold tracking-[-0.02em] text-ink">AbsenceFlow</span>
        </div>

        <main className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-[400px]">{children}</div>
        </main>

        <footer className="text-label font-normal normal-case tracking-normal text-ink-muted">
          AbsenceFlow Logistics Platform © {new Date().getFullYear()}
        </footer>
      </div>
    </div>
  );
}
