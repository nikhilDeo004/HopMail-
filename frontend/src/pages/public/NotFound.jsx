import { Link } from "react-router-dom";

import Logo from "@/components/common/Logo";


export default function NotFound() {
  return (
    <div className="grid h-screen place-items-center text-center">
      <div>
        <Logo className="mx-auto mb-5 h-14 w-14" />
        <p className="text-5xl font-semibold">404</p>
        <p className="mt-2 text-muted">This page hopped away. It does not exist.</p>
        <Link to="/" className="mt-4 inline-block underline">
          Go home
        </Link>
      </div>
    </div>
  );
}
