# Fuzzy Matching for User Spelling Mistakes

**Date:** December 19, 2025  
**Issue:** AI returns 0 results when users make spelling mistakes in search queries

---

## 🚨 Original Problem

**User Query:** "how many contacts for Sedubhar village"  
**Actual Village Name:** "Shedubhar"  

The AI generated:
```sql
SELECT COUNT(c.Id) FROM Contacts c JOIN Village v ON c.VillageId = v.Id WHERE v.Name = 'Sedbhar';
```

**Result:** 0 (because "Sedbhar" doesn't exactly match "Shedubhar")

---

## 🛠️ Solution: Fuzzy Matching Instructions

Updated the LLM prompts to instruct the AI to use **fuzzy matching techniques** when searching for text values.

### Database-Specific Fuzzy Matching

| Database | Technique | Example |
|----------|-----------|---------|
| **MSSQL** | `SOUNDEX()`, `DIFFERENCE()`, `LIKE` | `WHERE SOUNDEX(Name) = SOUNDEX('Sedbhar') OR Name LIKE '%Sed%'` |
| **MySQL** | `SOUNDEX()`, `LIKE` | `WHERE SOUNDEX(Name) = SOUNDEX('Sedbhar') OR Name LIKE '%Sed%'` |
| **PostgreSQL** | `ILIKE`, `SIMILARITY()` | `WHERE Name ILIKE '%Sed%'` |
| **SQLite** | `LIKE` with `LOWER()` | `WHERE LOWER(Name) LIKE '%sed%'` |

---

## 📝 Code Changes

### File: `localdbai/ingest/services/llm_client.py`

#### MSSQL Dialect (Enhanced)
```python
sql_dialect = (
    "Generate T-SQL (SQL Server) compatible SQL.\n"
    # ... other tips ...
    
    "FUZZY MATCHING (CRITICAL for user searches):\n"
    "When searching for names, places, or text values, users may have spelling mistakes.\n"
    "To handle typos, use these techniques:\n"
    "1. SOUNDEX: Match phonetically similar names\n"
    "   Example: WHERE SOUNDEX(v.Name) = SOUNDEX('Sedbhar')\n"
    "2. LIKE with wildcards: Match partial names\n"
    "   Example: WHERE v.Name LIKE '%Sed%' OR v.Name LIKE '%Shed%'\n"
    "3. DIFFERENCE: Returns similarity score (4=exact, 0=no match)\n"
    "   Example: WHERE DIFFERENCE(v.Name, 'Sedbhar') >= 3\n"
    "BEST PRACTICE: When searching text values, prefer:\n"
    "   WHERE v.Name LIKE '%' + 'search_term' + '%' OR SOUNDEX(v.Name) = SOUNDEX('search_term')\n"
)
```

#### MySQL Dialect
```python
"FUZZY MATCHING for user typos:\n"
"Use LIKE '%search%' or SOUNDEX(col) = SOUNDEX('term') for partial/phonetic matches.\n"
```

#### PostgreSQL Dialect
```python
"FUZZY MATCHING for user typos:\n"
"Use ILIKE '%search%' for case-insensitive partial matches, or SIMILARITY function.\n"
```

#### SQLite Dialect
```python
"FUZZY MATCHING for user typos:\n"
"Use LIKE '%search%' for partial matches: WHERE LOWER(name) LIKE '%' || LOWER('term') || '%'\n"
```

---

## 🎯 Expected Behavior After Fix

### Before Fix
```
User: "how many contacts for Sedubhar village"
SQL: WHERE v.Name = 'Sedbhar'
Result: 0
```

### After Fix
```
User: "how many contacts for Sedubhar village"
SQL: WHERE v.Name LIKE '%Sed%' OR SOUNDEX(v.Name) = SOUNDEX('Sedubhar')
Result: Matches "Shedubhar" and returns correct count
```

---

## 📚 SQL Server Fuzzy Matching Functions

### 1. SOUNDEX()
Converts a string to a 4-character code based on pronunciation.

```sql
-- Returns same code for phonetically similar words
SELECT SOUNDEX('Shedubhar')  -- Returns 'S316'
SELECT SOUNDEX('Sedubhar')   -- Returns 'S316' (same!)
SELECT SOUNDEX('Sedbhar')    -- Returns 'S316' (same!)
```

**Usage:**
```sql
SELECT COUNT(*) FROM Contacts c
JOIN Village v ON c.VillageId = v.Id
WHERE SOUNDEX(v.Name) = SOUNDEX('Sedubhar')
```

### 2. DIFFERENCE()
Compares two SOUNDEX values and returns a similarity score (0-4).

```sql
-- Returns 4 for exact/very similar, 0 for completely different
SELECT DIFFERENCE('Shedubhar', 'Sedubhar')  -- Returns 4 (very similar)
SELECT DIFFERENCE('Shedubhar', 'Mumbai')    -- Returns 2 (not similar)
```

**Usage:**
```sql
SELECT * FROM Village
WHERE DIFFERENCE(Name, 'Sedubhar') >= 3
ORDER BY DIFFERENCE(Name, 'Sedubhar') DESC
```

### 3. LIKE with Wildcards
Simple pattern matching.

```sql
SELECT COUNT(*) FROM Contacts c
JOIN Village v ON c.VillageId = v.Id
WHERE v.Name LIKE '%Sed%' OR v.Name LIKE '%Shed%'
```

### 4. Combined Approach (Best)
```sql
SELECT COUNT(*) AS ContactCount, v.Name AS VillageName
FROM Contacts c
JOIN Village v ON c.VillageId = v.Id
WHERE v.Name LIKE '%Sed%' 
   OR v.Name LIKE '%Shed%'
   OR SOUNDEX(v.Name) = SOUNDEX('Sedubhar')
GROUP BY v.Name
```

---

## ⚠️ Limitations

1. **SOUNDEX is English-optimized**: Works best for English phonetics. May not work well for non-English names.

2. **LIKE is slow on large tables**: Without an index, `LIKE '%term%'` scans all rows. Consider full-text search for very large datasets.

3. **False positives**: Fuzzy matching may return unintended matches. The AI should order results by relevance when possible.

---

## 🔮 Future Improvements

1. **Full-Text Search**: Implement SQL Server's full-text search for better performance on large datasets.

2. **Levenshtein Distance**: Add custom function for edit-distance matching (number of character changes needed).

3. **N-gram indexing**: Pre-compute search tokens for faster fuzzy lookups.

4. **Suggestion System**: When 0 results found, automatically search for similar names and suggest corrections.

---

*Documentation generated by Antigravity AI Assistant*
