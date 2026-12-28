// Demonstration mock data used while the FastAPI backend and ML pipeline
// are not yet connected. Values simulate Olist Brazilian E-Commerce orders.

export const MOCK_DASHBOARD_SUMMARY = {
  isMock: true,
  totalPredictions: 14820,
  avgPredictedDays: 11.4,
  activeModel: {
    name: "Ridge Regression",
    version: "v1.0-demo",
  },
  validationRmse: 4.18,
};

export const MOCK_ACTIVITY_SERIES = {
  "7d": [
    { date: "Dec 22", predictions: 184 },
    { date: "Dec 23", predictions: 212 },
    { date: "Dec 24", predictions: 196 },
    { date: "Dec 25", predictions: 148 },
    { date: "Dec 26", predictions: 229 },
    { date: "Dec 27", predictions: 264 },
    { date: "Dec 28", predictions: 241 },
  ],
  "30d": [
    { date: "Nov 29", predictions: 142 },
    { date: "Dec 02", predictions: 168 },
    { date: "Dec 05", predictions: 195 },
    { date: "Dec 08", predictions: 179 },
    { date: "Dec 11", predictions: 214 },
    { date: "Dec 14", predictions: 203 },
    { date: "Dec 17", predictions: 238 },
    { date: "Dec 20", predictions: 221 },
    { date: "Dec 23", predictions: 212 },
    { date: "Dec 26", predictions: 229 },
    { date: "Dec 28", predictions: 241 },
  ],
  "90d": [
    { date: "Oct 05", predictions: 118 },
    { date: "Oct 15", predictions: 134 },
    { date: "Oct 25", predictions: 149 },
    { date: "Nov 04", predictions: 162 },
    { date: "Nov 14", predictions: 188 },
    { date: "Nov 24", predictions: 246 },
    { date: "Dec 04", predictions: 191 },
    { date: "Dec 14", predictions: 203 },
    { date: "Dec 24", predictions: 196 },
    { date: "Dec 28", predictions: 241 },
  ],
};

export const MOCK_RECENT_PREDICTIONS = [
  {
    id: "PRD-9482",
    productCategory: "Electronics",
    sellerLocation: "Sao Paulo, SP",
    customerLocation: "Rio de Janeiro, RJ",
    predictedDays: 6.2,
    createdAt: "2026-12-28T11:40:00Z",
  },
  {
    id: "PRD-9481",
    productCategory: "Furniture & Decor",
    sellerLocation: "Curitiba, PR",
    customerLocation: "Salvador, BA",
    predictedDays: 14.8,
    createdAt: "2026-12-28T10:15:00Z",
  },
  {
    id: "PRD-9480",
    productCategory: "Health & Beauty",
    sellerLocation: "Belo Horizonte, MG",
    customerLocation: "Campinas, SP",
    predictedDays: 5.4,
    createdAt: "2026-12-28T09:05:00Z",
  },
  {
    id: "PRD-9479",
    productCategory: "Sports & Leisure",
    sellerLocation: "Porto Alegre, RS",
    customerLocation: "Recife, PE",
    predictedDays: 16.5,
    createdAt: "2026-12-27T18:30:00Z",
  },
  {
    id: "PRD-9478",
    productCategory: "Bed Bath & Table",
    sellerLocation: "Ribeirao Preto, SP",
    customerLocation: "Brasilia, DF",
    predictedDays: 8.9,
    createdAt: "2026-12-27T16:12:00Z",
  },
];

