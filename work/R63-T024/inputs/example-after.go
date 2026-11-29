package ledger

import (
	"bytes"
	"fmt"
	"sort"
	"strings"
	"time"
)

type Entry struct {
	Date        string // "Y-m-d"
	Description string
	Change      int // in cents
}

func FormatLedger(currency, locale string, entries []Entry) (string, error) {
	symbol, found := currencySymbols[currency]
	if !found {
		return "", fmt.Errorf("Invalid or unknown currency %q", currency)
	}
	locInfo, found := locales[locale]
	if !found {
		return "", fmt.Errorf("Invalid or unknown locale %q", locale)
	}
	entriesCopy := make([]Entry, len(entries))
	copy(entriesCopy, entries)
	sort.Sort(entrySlice(entriesCopy))
	var buf bytes.Buffer
	buf.WriteString(fmt.Sprintf("%-10s | %-25s | %-13s\n",
		locInfo.translations["date"],
		locInfo.translations["descr"],
		locInfo.translations["change"]))
	for _, entry := range entriesCopy {
		date, err := time.Parse("2006-01-02", entry.Date)
		if err != nil {
			return "", err
		}
		description := entry.Description
		if len(description) > 25 {
			description = description[:22] + "..."
		}
		buf.WriteString(fmt.Sprintf("%-10s | %-25s | %13s\n",
			locInfo.dateString(date),
			description,
			locInfo.currencyString(symbol, entry.Change)))
	}
	return buf.String(), nil
}

var currencySymbols = map[string]string{
	"USD": "$",
	"EUR": "€",
}

type localeInfo struct {
	currency     func(symbol string, cents int, negative bool) string
	dateFormat   string
	translations map[string]string
}

func (f localeInfo) currencyString(symbol string, cents int) string {
	negative := false
	if cents < 0 {
		cents *= -1
		negative = true
	}
	return f.currency(symbol, cents, negative)
}

func (f localeInfo) dateString(t time.Time) string {
	return t.Format(f.dateFormat)
}

var locales = map[string]localeInfo{
	"nl-NL": {
		currency:   dutchCurrencyFormat,
		dateFormat: "02-01-2006",
		translations: map[string]string{
			"date":   "Datum",
			"descr":  "Omschrijving",
			"change": "Verandering",
		},
	},
	"en-US": {
		currency:   americanCurrencyFormat,
		dateFormat: "01/02/2006",
		translations: map[string]string{
			"date":   "Date",
			"descr":  "Description",
			"change": "Change",
		},
	},
}

// The sign and amount are passed in separately to simplify some logic.
func dutchCurrencyFormat(symbol string, cents int, negative bool) string {
	var buf bytes.Buffer
	buf.WriteString(symbol)
	buf.WriteRune(' ')
	if negative {
		buf.WriteRune('-')
	}
	buf.WriteString(moneyToString(cents, ".", ","))
	buf.WriteRune(' ') // To keep alignment in report
	return buf.String()
}

func americanCurrencyFormat(symbol string, cents int, negative bool) string {
	var buf bytes.Buffer
	if negative {
		buf.WriteRune('(')
	}
	buf.WriteString(symbol)
	buf.WriteString(moneyToString(cents, ",", "."))
	if negative {
		buf.WriteRune(')')
	} else {
		buf.WriteRune(' ') // To keep alignment in report
	}
	return buf.String()
}

// Precondition: cents is not negative
func moneyToString(cents int, thousandsSep, decimalSep string) string {
	centsStr := fmt.Sprintf("%03d", cents) // Pad to 3 digits
	centsPart := centsStr[len(centsStr)-2:]
	wholeAmount := centsStr[:len(centsStr)-2]

	// Collect digit groups from right to left, then reverse them for display.
	var groupsFromRight []string
	for len(wholeAmount) > 3 {
		groupsFromRight = append(groupsFromRight, wholeAmount[len(wholeAmount)-3:])
		wholeAmount = wholeAmount[:len(wholeAmount)-3]
	}
	if len(wholeAmount) > 0 {
		groupsFromRight = append(groupsFromRight, wholeAmount)
	}

	groupsInDisplayOrder := make([]string, 0, len(groupsFromRight))
	for i := len(groupsFromRight) - 1; i >= 0; i-- {
		groupsInDisplayOrder = append(groupsInDisplayOrder, groupsFromRight[i])
	}

	var buf bytes.Buffer
	buf.WriteString(strings.Join(groupsInDisplayOrder, thousandsSep))
	buf.WriteString(decimalSep)
	buf.WriteString(centsPart)
	return buf.String()
}

type entrySlice []Entry

func (e entrySlice) Len() int {
	return len(e)
}

func (e entrySlice) Swap(i, j int) {
	e[i], e[j] = e[j], e[i]
}

func (e entrySlice) Less(i, j int) bool {
	if e[i].Date != e[j].Date {
		// ISO dates sort nicely
		return e[i].Date < e[j].Date
	}
	if e[i].Description != e[j].Description {
		return e[i].Description < e[j].Description
	}
	return e[i].Change < e[j].Change
}
