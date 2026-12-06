<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" xmlns:fo="http://www.w3.org/1999/XSL/Format">
  <xsl:output method="xml" encoding="UTF-8" indent="yes"/>
  <xsl:template match="/loanSchedule">
    <fo:root font-family="Helvetica" font-size="9pt" color="#20272c">
      <fo:layout-master-set><fo:simple-page-master master-name="A4" page-width="210mm" page-height="297mm" margin="15mm">
        <fo:region-body margin-top="8mm" margin-bottom="9mm"/><fo:region-before extent="7mm"/><fo:region-after extent="8mm"/>
      </fo:simple-page-master></fo:layout-master-set>
      <fo:page-sequence master-reference="A4">
        <fo:static-content flow-name="xsl-region-before"><fo:block font-size="8pt">HELVETIA / SAMPLE</fo:block></fo:static-content>
        <fo:static-content flow-name="xsl-region-after"><fo:block text-align="end" font-size="8pt"><xsl:value-of select="labels/page"/> <fo:page-number/> / <fo:page-number-citation-last ref-id="loan-end"/></fo:block></fo:static-content>
        <fo:flow flow-name="xsl-region-body">
          <fo:block font-size="21pt" border-top="2pt solid #264a59" padding-top="10pt" space-after="12pt"><xsl:value-of select="labels/title"/></fo:block>
          <fo:block><xsl:value-of select="labels/reference"/>: <xsl:value-of select="@reference"/></fo:block>
          <fo:block><xsl:value-of select="labels/principal"/>: <xsl:value-of select="@principal"/></fo:block>
          <fo:block><xsl:value-of select="labels/rate"/>: <xsl:value-of select="@rate"/></fo:block>
          <fo:block><xsl:value-of select="labels/term"/>: <xsl:value-of select="@term"/></fo:block>
          <fo:block><xsl:value-of select="labels/interest"/>: <xsl:value-of select="@interest"/></fo:block>
          <fo:block font-weight="bold"><xsl:value-of select="labels/total"/>: <xsl:value-of select="@total"/></fo:block>
          <fo:block font-size="8pt" space-before="8pt" space-after="12pt"><xsl:value-of select="labels/note"/></fo:block>
          <fo:table table-layout="fixed" width="100%" font-size="8pt">
            <fo:table-column column-width="7%"/><fo:table-column column-width="17%"/><fo:table-column column-width="19%"/><fo:table-column column-width="19%"/><fo:table-column column-width="19%"/><fo:table-column column-width="19%"/>
            <fo:table-header background-color="#e9eef0"><fo:table-row>
              <xsl:for-each select="labels/number|labels/date|labels/capital|labels/charge|labels/payment|labels/balance"><fo:table-cell padding="4pt"><fo:block font-weight="bold"><xsl:value-of select="."/></fo:block></fo:table-cell></xsl:for-each>
            </fo:table-row></fo:table-header>
            <fo:table-body><xsl:for-each select="row"><fo:table-row keep-together.within-page="always">
              <xsl:call-template name="cell"><xsl:with-param name="value" select="@number"/></xsl:call-template>
              <xsl:call-template name="cell"><xsl:with-param name="value" select="@date"/></xsl:call-template>
              <xsl:call-template name="cell"><xsl:with-param name="value" select="@capital"/><xsl:with-param name="align" select="'end'"/></xsl:call-template>
              <xsl:call-template name="cell"><xsl:with-param name="value" select="@charge"/><xsl:with-param name="align" select="'end'"/></xsl:call-template>
              <xsl:call-template name="cell"><xsl:with-param name="value" select="@payment"/><xsl:with-param name="align" select="'end'"/></xsl:call-template>
              <xsl:call-template name="cell"><xsl:with-param name="value" select="@balance"/><xsl:with-param name="align" select="'end'"/></xsl:call-template>
            </fo:table-row></xsl:for-each></fo:table-body>
          </fo:table><fo:block id="loan-end"/>
        </fo:flow>
      </fo:page-sequence>
    </fo:root>
  </xsl:template>
  <xsl:template name="cell"><xsl:param name="value"/><xsl:param name="align" select="'start'"/>
    <fo:table-cell padding="4pt" border-bottom="0.5pt solid #d5dadc"><fo:block text-align="{$align}"><xsl:value-of select="$value"/></fo:block></fo:table-cell>
  </xsl:template>
</xsl:stylesheet>
