import { Star } from 'lucide-react'
import { useRestaurantRating } from '@/hooks/useFeedback'
import { useTranslation } from '@/i18n'
import { cn } from '@/lib/cn'
import { Skeleton } from '@/components/states/LoadingSkeleton'

export function RestaurantRatingSummary({ restaurantId }: { restaurantId: number }) {
  const { t } = useTranslation()
  const { data, isLoading, isError } = useRestaurantRating(restaurantId)
  const averageRating = data?.average_rating

  return (
    <section
      aria-labelledby={`restaurant-rating-${restaurantId}`}
      className="rounded-xl border border-neutral-200 bg-white p-4"
    >
      <h2 id={`restaurant-rating-${restaurantId}`} className="text-sm font-semibold text-neutral-900">
        {t('restaurant.rating.title')}
      </h2>
      {isLoading && <Skeleton className="mt-3 h-6 w-40" />}
      {isError && (
        <p role="alert" className="mt-2 text-sm text-danger-700">
          {t('restaurant.rating.loadError')}
        </p>
      )}
      {!isLoading && !isError && data && !data.has_ratings && (
        <p className="mt-2 text-sm text-neutral-500">{t('restaurant.rating.noRatings')}</p>
      )}
      {!isLoading && !isError && data?.has_ratings && averageRating !== null && averageRating !== undefined && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-0.5" aria-label={`${averageRating} / 5`}>
            {[1, 2, 3, 4, 5].map((rating) => (
              <Star
                key={rating}
                aria-hidden="true"
                className={cn(
                  'size-4',
                  rating <= Math.round(averageRating)
                    ? 'fill-warning-400 text-warning-400'
                    : 'text-neutral-200',
                )}
              />
            ))}
          </div>
          <span className="text-sm font-semibold text-neutral-800">
            {averageRating.toFixed(1)}
          </span>
          <span className="text-xs text-neutral-500">
            {t('restaurant.rating.count', { count: data.total_ratings })}
          </span>
        </div>
      )}
    </section>
  )
}
