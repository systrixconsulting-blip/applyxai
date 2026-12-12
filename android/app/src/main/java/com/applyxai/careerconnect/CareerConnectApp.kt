package com.applyxai.careerconnect

import android.app.Application
import com.applyxai.careerconnect.data.SessionRepository
import com.applyxai.careerconnect.data.api.ApiFactory

class CareerConnectApp : Application() {
    lateinit var session: SessionRepository
        private set

    override fun onCreate() {
        super.onCreate()
        session = SessionRepository(this)
        ApiFactory.init(session)
    }
}
