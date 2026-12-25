import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";

export default function PublicLoading() {
  return (
    <LoadingRegion>
      <div className="bg-primary-50 lg:rounded-br-[4.5rem]">
        <div className="container-page flex flex-col gap-4 py-10">
          <Skeleton className="h-4 w-40" />
          <Skeleton className="h-10 w-72 max-w-full" />
          <Skeleton className="h-5 w-120 max-w-full" />
        </div>
      </div>
      <div className="container-page grid grid-cols-1 gap-5 py-10 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }, (_, index) => (
          <Skeleton key={index} className="h-44 rounded-lg" />
        ))}
      </div>
    </LoadingRegion>
  );
}
