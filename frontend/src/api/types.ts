// Friendly aliases over the types generated from the backend's OpenAPI schema
// (`make api-types` regenerates schema.d.ts), so the frontend cannot drift from the API.
import type { components } from './schema'

type Schemas = components['schemas']

export type Transaction = Schemas['TransactionOut']
export type Receipt = Schemas['ReceiptOut']
export type Match = Schemas['MatchOut']
export type Summary = Schemas['Summary']
export type AppConfig = Schemas['AppConfig']
export type UploadResult = Schemas['UploadResult']
export type ReceiptPatch = Schemas['ReceiptPatch']
export type MatchStatus = Match['status']
export type TransactionStatus = Transaction['status']
export type ReceiptStatus = Receipt['status']
