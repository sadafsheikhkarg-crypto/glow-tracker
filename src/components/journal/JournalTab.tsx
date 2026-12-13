import { CheckInCard } from './CheckInCard'
import { PhotoCompare } from './PhotoCompare'
import { WeeklyOverview } from './WeeklyOverview'
import { SupplyList } from './SupplyList'
import { DataCard } from './DataCard'
import { dateKey } from '../../lib/date'

export function JournalTab({ now }: { now: Date }) {
  const today = dateKey(now)
  return (
    <div className="space-y-4">
      <CheckInCard today={today} />
      <WeeklyOverview now={now} />
      <PhotoCompare today={today} />
      <SupplyList />
      <DataCard />
    </div>
  )
}
