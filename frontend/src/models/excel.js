function xmlText(value) {
  return String(value ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}

function cell(value) {
  const number = typeof value === 'number' && Number.isFinite(value)
  const content = number ? value : xmlText(value)
  return `<Cell><Data ss:Type="${number ? 'Number' : 'String'}">${content}</Data></Cell>`
}

export function exportExcel({ filename, sheet, headers, rows }) {
  const name = xmlText(String(sheet || 'Feuille').replace(/[\\/?*[\]:]/g, ' ').slice(0, 31))
  const line = (values) => `<Row>${values.map(cell).join('')}</Row>`
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<?mso-application progid="Excel.Sheet"?>
<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">
<Worksheet ss:Name="${name}"><Table>
${line(headers)}
${rows.map(line).join('')}
</Table></Worksheet>
</Workbook>`
  const blob = new Blob([xml], { type: 'application/vnd.ms-excel;charset=utf-8' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = filename.endsWith('.xls') ? filename : `${filename}.xls`
  link.click()
  URL.revokeObjectURL(link.href)
}

export const USER_IMPORT_HEADERS = ['Nom', 'Téléphone', 'Réseau', 'Statut']

export function downloadUserImportTemplate() {
  exportExcel({
    filename: 'modele-import-utilisateurs.xls',
    sheet: 'Utilisateurs',
    headers: USER_IMPORT_HEADERS,
    rows: [
      ['Jean Mwamba', '810123456', 'orange', 'actif'],
      ['Aline Mputu', '+243815000002', 'airtel', 'actif'],
      ['Paul Kabasele', '0812345678', 'mpesa', 'suspendu'],
    ],
  })
}

export const PDR_IMPORT_HEADERS = [
  'Nom',
  'Responsable',
  'Téléphone',
  'Adresse',
  'Commune',
  'Ville',
  'Latitude',
  'Longitude',
  'Réseaux',
  'Horaires',
  'Statut',
  'Dépôts',
]

export function downloadPdrImportTemplate() {
  exportExcel({
    filename: 'modele-import-points-de-retrait.xls',
    sheet: 'Points de retrait',
    headers: PDR_IMPORT_HEADERS,
    rows: [
      ['Kiosque Gombe', 'Jean Mwamba', '810123456', 'Av. du Port 12', 'Gombe', 'Kinshasa', '-4.3038', '15.3005', 'orange,airtel,mpesa,afrimoney', '07:00 - 20:00', 'actif', 'oui'],
      ['Point Limete', 'Aline Mputu', '815000002', 'Blvd Lumumba', 'Limete', 'Kinshasa', '-4.3580', '15.3380', 'orange,airtel', '08:00 - 19:00', 'actif', 'oui'],
    ],
  })
}

function decodeXml(value) {
  return String(value ?? '')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'")
    .replace(/&amp;/g, '&')
    .trim()
}

function parseSpreadsheetXml(text) {
  const rows = []
  const rowMatches = text.match(/<Row\b[^>]*>[\s\S]*?<\/Row>/gi) || []
  for (const rowXml of rowMatches) {
    const cells = []
    const cellRegex = /<Cell\b([^>]*)>([\s\S]*?)<\/Cell>|<Cell\b([^>]*)\/>/gi
    let match
    let nextIndex = 1
    while ((match = cellRegex.exec(rowXml))) {
      const attrs = match[1] || match[3] || ''
      const indexMatch = attrs.match(/ss:Index="(\d+)"/i)
      const index = indexMatch ? Number(indexMatch[1]) : nextIndex
      while (cells.length < index - 1) cells.push('')
      const body = match[2] || ''
      const dataMatch = body.match(/<Data\b[^>]*>([\s\S]*?)<\/Data>/i)
      cells[index - 1] = decodeXml(dataMatch ? dataMatch[1] : '')
      nextIndex = index + 1
    }
    if (cells.some((value) => String(value).trim())) rows.push(cells)
  }
  return rows
}

function parseDelimited(text) {
  const normalized = text.replace(/^\uFEFF/, '').replace(/\r\n/g, '\n').replace(/\r/g, '\n')
  const lines = normalized.split('\n').filter((line) => line.trim())
  if (!lines.length) return []
  const delimiter = lines[0].includes(';') ? ';' : ','
  return lines.map((line) => {
    const cells = []
    let current = ''
    let quoted = false
    for (let i = 0; i < line.length; i += 1) {
      const ch = line[i]
      if (ch === '"') {
        if (quoted && line[i + 1] === '"') {
          current += '"'
          i += 1
        } else {
          quoted = !quoted
        }
        continue
      }
      if (ch === delimiter && !quoted) {
        cells.push(current.trim())
        current = ''
        continue
      }
      current += ch
    }
    cells.push(current.trim())
    return cells
  })
}

function headerKey(value) {
  return String(value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '')
}

function mapUserRows(table) {
  if (!table.length) return []
  const headers = table[0].map(headerKey)
  const find = (...names) => {
    for (const name of names) {
      const index = headers.indexOf(name)
      if (index >= 0) return index
    }
    return -1
  }
  let nameIdx = find('nom', 'name', 'fullname')
  let phoneIdx = find('telephone', 'phone', 'numero', 'msisdn')
  let networkIdx = find('reseau', 'network', 'operateur')
  let statusIdx = find('statut', 'status', 'etat')

  let dataRows = table.slice(1)
  if (nameIdx < 0 || phoneIdx < 0) {
    // Fichier sans en-tête : Nom | Téléphone | Réseau | Statut
    nameIdx = 0
    phoneIdx = 1
    networkIdx = 2
    statusIdx = 3
    dataRows = table
  }

  return dataRows
    .map((cells) => ({
      name: String(cells[nameIdx] ?? '').trim(),
      phone: String(cells[phoneIdx] ?? '').trim(),
      network: String(cells[networkIdx] ?? '').trim(),
      status: String(cells[statusIdx] ?? '').trim() || 'actif',
    }))
    .filter((row) => row.name || row.phone)
}

async function readImportTable(file) {
  const name = String(file?.name || '').toLowerCase()
  const text = await file.text()
  if (name.endsWith('.csv') || name.endsWith('.txt')) {
    return parseDelimited(text)
  }
  if (text.includes('<Workbook') || text.includes('<Row')) {
    return parseSpreadsheetXml(text)
  }
  if (name.endsWith('.xlsx') || name.endsWith('.xlsm')) {
    throw new Error('Enregistrez le fichier au format Excel .xls (modèle fourni) ou CSV, puis réessayez.')
  }
  return text.includes(',') || text.includes(';') ? parseDelimited(text) : parseSpreadsheetXml(text)
}

export async function parseUserImportFile(file) {
  const users = mapUserRows(await readImportTable(file))
  if (!users.length) throw new Error('Aucune ligne utilisateur trouvée dans le fichier.')
  return users
}

function splitNetworks(raw) {
  const parts = String(raw || '')
    .split(/[,;/|]+/)
    .map((item) => item.trim().toLowerCase())
    .filter(Boolean)
  const allowed = new Set(['orange', 'airtel', 'mpesa', 'afrimoney'])
  const cleaned = parts.filter((item) => allowed.has(item))
  return cleaned.length ? cleaned : ['orange', 'airtel', 'mpesa', 'afrimoney']
}

function mapPdrRows(table) {
  if (!table.length) return []
  const headers = table[0].map(headerKey)
  const find = (...names) => {
    for (const name of names) {
      const index = headers.indexOf(name)
      if (index >= 0) return index
    }
    return -1
  }
  let nameIdx = find('nom', 'name', 'point')
  let managerIdx = find('responsable', 'manager', 'managername', 'gerant')
  let phoneIdx = find('telephone', 'phone', 'numero', 'msisdn')
  let addressIdx = find('adresse', 'address')
  let communeIdx = find('commune')
  let cityIdx = find('ville', 'city')
  let latIdx = find('latitude', 'lat')
  let lngIdx = find('longitude', 'lng', 'lon')
  let networksIdx = find('reseaux', 'networks', 'operateurs')
  let hoursIdx = find('horaires', 'openinghours', 'hours')
  let statusIdx = find('statut', 'status', 'etat')
  let depositsIdx = find('depots', 'deposits', 'acceptedepots')

  let dataRows = table.slice(1)
  if (nameIdx < 0 || phoneIdx < 0) {
    nameIdx = 0
    managerIdx = 1
    phoneIdx = 2
    addressIdx = 3
    communeIdx = 4
    cityIdx = 5
    latIdx = 6
    lngIdx = 7
    networksIdx = 8
    hoursIdx = 9
    statusIdx = 10
    depositsIdx = 11
    dataRows = table
  }

  return dataRows
    .map((cells) => ({
      name: String(cells[nameIdx] ?? '').trim(),
      manager_name: String(cells[managerIdx] ?? cells[nameIdx] ?? '').trim(),
      phone: String(cells[phoneIdx] ?? '').trim(),
      address: String(cells[addressIdx] ?? '').trim(),
      commune: String(cells[communeIdx] ?? '').trim(),
      city: String(cells[cityIdx] ?? '').trim() || 'Kinshasa',
      lat: String(cells[latIdx] ?? '').trim(),
      lng: String(cells[lngIdx] ?? '').trim(),
      networks: splitNetworks(cells[networksIdx]),
      opening_hours: String(cells[hoursIdx] ?? '').trim() || '07:00 - 20:00',
      status: String(cells[statusIdx] ?? '').trim() || 'actif',
      accepts_deposits: String(cells[depositsIdx] ?? '').trim() || 'oui',
    }))
    .filter((row) => row.name || row.phone)
}

export async function parsePdrImportFile(file) {
  const rows = mapPdrRows(await readImportTable(file))
  if (!rows.length) throw new Error('Aucune ligne PDR trouvée dans le fichier.')
  return rows
}
