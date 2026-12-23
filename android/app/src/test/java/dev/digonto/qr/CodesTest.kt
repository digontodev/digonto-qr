package dev.digonto.qr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CodesTest {

    @Test fun wifiIsEscapedAndReadBack() {
        val s = Codes.wifi("Home;Net", "pa:ss,1", "WPA")
        assertEquals("WIFI:T:WPA;S:Home\\;Net;P:pa\\:ss\\,1;;", s)
        val r = Codes.parse(s)
        assertEquals(Kind.WIFI, r.kind)
        assertEquals("Home;Net", r.field("Network"))
        assertEquals("pa:ss,1", r.field("Password"))
    }

    @Test fun openWifi() {
        assertEquals("WIFI:T:nopass;S:Cafe;;", Codes.wifi("Cafe", ""))
        assertEquals(null, Codes.parse("WIFI:T:nopass;S:Cafe;;").field("Password"))
    }

    @Test fun contactRoundTrip() {
        val s = Codes.contact("Razaur Rahman", "+49 152 1", "a@b.de", "Digonto")
        assertTrue(s.startsWith("BEGIN:VCARD"))
        val r = Codes.parse(s)
        assertEquals(Kind.CONTACT, r.kind)
        assertEquals("Razaur Rahman", r.field("Name"))
        assertEquals("+49 152 1", r.field("Phone"))
        assertEquals("Digonto", r.field("Company"))
    }

    @Test fun emailWithSubject() {
        val s = Codes.email("a@b.de", "Hallo Welt", "ä")
        assertEquals("mailto:a@b.de?subject=Hallo%20Welt&body=%C3%A4", s)
        val r = Codes.parse(s)
        assertEquals(Kind.EMAIL, r.kind)
        assertEquals("Hallo Welt", r.field("Subject"))
        assertEquals("ä", r.field("Message"))
    }

    @Test fun links() {
        assertEquals("https://digonto.dev", Codes.link("digonto.dev"))
        assertEquals("http://x.de", Codes.link("http://x.de"))
        assertEquals(Kind.LINK, Codes.parse("https://www.digonto.dev/apps").kind)
        assertEquals("digonto.dev", Codes.parse("https://www.digonto.dev/apps").title)
    }

    @Test fun phoneSmsProductText() {
        assertEquals("tel:+49152", Codes.phone("+49 (152)"))
        assertEquals(Kind.SMS, Codes.parse(Codes.sms("+49 1", "hi")).kind)
        assertEquals("hi", Codes.parse("SMSTO:+491:hi").field("Message"))
        assertEquals(Kind.PRODUCT, Codes.parse("4006381333931").kind)
        assertEquals(Kind.TEXT, Codes.parse("just words").kind)
    }

    @Test fun mecard() {
        val r = Codes.parse("MECARD:N:Rahman,Razaur;TEL:+491;EMAIL:a@b.de;;")
        assertEquals(Kind.CONTACT, r.kind)
        assertEquals("Razaur Rahman", r.field("Name"))
    }
}
