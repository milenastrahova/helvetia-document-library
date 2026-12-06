<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
  <xsl:output method="html" encoding="UTF-8"/>
  <xsl:template match="/loanSchedule">
    <html lang="{translate(@locale,'_','-')}">
      <head><meta charset="UTF-8"/><title><xsl:value-of select="labels/title"/></title>
        <style>
          @page {size:A4; margin:19mm 15mm 19mm;
            @top-left {content:"HELVETIA / SAMPLE"; font:8pt sans-serif; color:#626971}
            @bottom-right {content:counter(page) " / " counter(pages); font:8pt sans-serif; color:#626971}}
          body {font:9pt/1.35 "DejaVu Sans",sans-serif; color:#20272c; margin:0}
          h1 {font-size:21pt; font-weight:normal; margin:12pt 0 15pt; border-top:2pt solid #264a59; padding-top:12pt}
          .meta {width:100%; border-collapse:collapse; margin-bottom:13pt}
          .meta td {padding:4pt; border-bottom:.5pt solid #c8d0d4}
          .meta td:nth-child(odd) {color:#505e66; width:24%}
          .schedule {width:100%; border-collapse:collapse; table-layout:fixed}
          .schedule th {font-size:8pt; background:#e9eef0; border-bottom:1pt solid #9faeb5; padding:6pt 4pt; text-align:left}
          .schedule td {font-size:8pt; padding:5pt 4pt; border-bottom:.5pt solid #d5dadc; white-space:nowrap}
          .schedule th:nth-child(n+3), .schedule td:nth-child(n+3) {text-align:right}
          thead {display:table-header-group} tr {break-inside:avoid}
          .note {font-size:8pt; color:#505e66; margin:12pt 0; break-inside:avoid}
        </style>
      </head>
      <body>
        <h1><xsl:value-of select="labels/title"/></h1>
        <table class="meta">
          <tr><td><xsl:value-of select="labels/reference"/></td><td colspan="3"><xsl:value-of select="@reference"/></td></tr>
          <tr><td><xsl:value-of select="labels/principal"/></td><td><xsl:value-of select="@principal"/></td><td><xsl:value-of select="labels/rate"/></td><td><xsl:value-of select="@rate"/></td></tr>
          <tr><td><xsl:value-of select="labels/interest"/></td><td><xsl:value-of select="@interest"/></td><td><xsl:value-of select="labels/term"/></td><td><xsl:value-of select="@term"/></td></tr>
          <tr><td><xsl:value-of select="labels/total"/></td><td colspan="3"><strong><xsl:value-of select="@total"/></strong></td></tr>
        </table>
        <p class="note"><xsl:value-of select="labels/note"/></p>
        <table class="schedule">
          <colgroup><col style="width:7%"/><col style="width:17%"/><col style="width:19%"/><col style="width:19%"/><col style="width:19%"/><col style="width:19%"/></colgroup>
          <thead><tr><xsl:for-each select="labels/number|labels/date|labels/capital|labels/charge|labels/payment|labels/balance"><th><xsl:value-of select="."/></th></xsl:for-each></tr></thead>
          <tbody><xsl:for-each select="row"><tr>
            <td><xsl:value-of select="@number"/></td><td><xsl:value-of select="@date"/></td><td><xsl:value-of select="@capital"/></td><td><xsl:value-of select="@charge"/></td><td><xsl:value-of select="@payment"/></td><td><xsl:value-of select="@balance"/></td>
          </tr></xsl:for-each></tbody>
        </table>
      </body>
    </html>
  </xsl:template>
</xsl:stylesheet>
