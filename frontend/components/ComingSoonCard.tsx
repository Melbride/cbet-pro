export default function ComingSoonCard({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div
      aria-disabled="true"
      className="rounded-lg border border-dashed border-gray-300 bg-gray-50 p-4 opacity-70"
    >
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-gray-500">{title}</h3>
        <span className="rounded-full bg-gray-200 px-2 py-0.5 text-xs text-gray-600">
          Coming Soon
        </span>
      </div>
      <p className="mt-1 text-sm text-gray-500">{description}</p>
    </div>
  );
}