import { randomUUID } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { createApp } from '../../src/api/app.js';
import { API_KEY_ENV_VAR, API_KEY_HEADER } from '../../src/api/middleware/apiKeyAuth.js';
import {
  FANTASY_FORECAST_WEEKLY_PLAYER_REQUEST_CONTRACT,
  FANTASY_FORECAST_WEEKLY_PLAYER_CONTRACT_VERSION,
  FANTASY_FORECAST_WEEKLY_PLAYER_SCORING_PROFILE,
  validateFantasyForecastWeeklyPlayerCardResponseV1,
  type FantasyForecastWeeklyPlayerCardResponseV1,
} from '../../src/contracts/fantasyForecastWeeklyPlayerV1.js';
import type { PlayerOpportunityInput } from '../../src/contracts/scoring.js';

const [inputPath, outputPath] = process.argv.slice(2);
const { season, week, players } = JSON.parse(readFileSync(inputPath, 'utf8')) as {
  season: number;
  week: number;
  players: PlayerOpportunityInput[];
};

// Exercise the real route, including authentication and schema validation, in
// one process. The local key is never written into an input or output artifact.
const localKey = randomUUID();
process.env[API_KEY_ENV_VAR] = localKey;
const app = createApp();
const rows: string[] = [];
for (const player of players) {
  const request = {
    contract: FANTASY_FORECAST_WEEKLY_PLAYER_REQUEST_CONTRACT,
    contract_version: FANTASY_FORECAST_WEEKLY_PLAYER_CONTRACT_VERSION,
    horizon: 'weekly',
    season,
    week,
    scoring_profile: FANTASY_FORECAST_WEEKLY_PLAYER_SCORING_PROFILE,
    league_context: { teams: 12, starters: { QB: 1, RB: 2, WR: 3, TE: 1, FLEX: 1 } },
    players: [player],
  };
  const http = await app.request('/api/tiber/weekly/player-card', {
    method: 'POST',
    headers: { 'content-type': 'application/json', [API_KEY_HEADER]: localKey },
    body: JSON.stringify(request),
  });
  const response = await http.json() as FantasyForecastWeeklyPlayerCardResponseV1;
  const issues = validateFantasyForecastWeeklyPlayerCardResponseV1(response);
  if (http.status !== 200 || !response.ok || issues.length) {
    throw new Error(JSON.stringify({ id: player.player_id, status: http.status, errors: response.errors, issues }));
  }
  const card = response.data.card;
  if (card.player_id !== player.player_id || card.season !== season || card.week !== week
      || card.scoring_mode !== 'weekly' || !Number.isFinite(card.expected_points)) {
    throw new Error(`Wrong identity, horizon or point forecast for ${player.player_id}`);
  }
  rows.push(JSON.stringify({ request, http_status: http.status, response }));
}
writeFileSync(outputPath, rows.join('\n') + '\n', { flag: 'wx' });
console.log(`${rows.length} weekly player-card requests returned HTTP 200 and passed the v1 response contract.`);
