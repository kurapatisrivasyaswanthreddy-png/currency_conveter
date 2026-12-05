import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <div className="card mx-auto max-w-md p-8 text-center">
      <p className="text-sm font-medium text-blue-700">404</p>
      <h1 className="mt-1 text-xl font-semibold text-slate-900">Page not found</h1>
      <p className="mt-2 text-slate-600">This page does not exist yet.</p>
      <Link to="/" className="btn-secondary mt-5">
        Back to the converter
      </Link>
    </div>
  );
}
