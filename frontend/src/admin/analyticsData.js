export const analyticsDemoListings = [
  { district: 'Kentron', rooms: 3, rent: 420000 },
  { district: 'Arabkir', rooms: 2, rent: 280000 },
  { district: 'Davtashen', rooms: 1, rent: 180000 },
  { district: 'Kentron', rooms: 4, rent: 580000 },
  { district: 'Arabkir', rooms: 3, rent: 340000 }
]

export function calculateAnalytics(listings) {
  const prices = listings
    .map(item => item.rent)
    .sort((a, b) => a - b)

  const total = prices.length
  const sum = prices.reduce((a, b) => a + b, 0)
  const average = total ? sum / total : null
  const middle = Math.floor(total / 2)

  const median = !total ? null : total % 2
    ? prices[middle]
    : (prices[middle - 1] + prices[middle]) / 2

  const districts = {}
  const rooms = {}

  for (const item of listings) {
    if (!districts[item.district]) {
      districts[item.district] = {
        count: 0,
        sum: 0
      }
    }

    districts[item.district].count++
    districts[item.district].sum += item.rent

    rooms[item.rooms] = (rooms[item.rooms] || 0) + 1
  }

  const byDistrict = Object.entries(districts)
    .map(([district, data]) => ({
      district,
      count: data.count,
      average: data.sum / data.count,
      percentage: data.count / total * 100
    }))

  const byRooms = Object.entries(rooms)
    .map(([room, count]) => ({
      rooms: Number(room),
      count,
      percentage: count / total * 100
    }))

  return {
    total,
    average,
    median,
    minimum: prices[0] ?? null,
    maximum: prices[total - 1] ?? null,
    byDistrict,
    byRooms
  }
}
