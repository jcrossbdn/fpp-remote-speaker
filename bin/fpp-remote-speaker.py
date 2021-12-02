#!/usr/bin/python3

# **** dependencies ****
#sudo apt install python3-rpi.gpio
#sudo chmod +x fpp-remote-speaker.py && sudo cp fpp-remote-speaker.service /etc/systemd/system/ && sudo chmod 664 /etc/systemd/system/fpp-remote-speaker.service && sudo systemctl daemon-reload && sudo systemctl start fpp-remote-speaker.service && sudo systemctl enable fpp-remote-speaker.service

import RPi.GPIO as GPIO
import time
from datetime import datetime
import urllib.request
import urllib.parse
import json
import sys

fppStatusURL = 'http://localhost/api/fppd/status'
fppVolumeURL = 'http://localhost/api/system/volume'
fppCommandURL ='http://localhost/api/command'
fppRemoteSpeakerDir = '/home/fpp/media/plugins/fpp-remote-speaker/'

debug=False
if len(sys.argv) > 1:
    debug=True

fppPlaying=False
localPlaying=False
localPlayedSongs=0
localCurrentSong=''
fppDied=0 #to track when fpp has not been playing for a period of time
fppObj={}

#load config on first run
f = open(fppRemoteSpeakerDir + 'config.json')
dt=datetime.now()
config = json.load(f)
lastConfigUpdate=datetime.timestamp(dt)

#setup GPIO inputs
if (config['gpioMode']=="BCM"):
    GPIO.setmode(GPIO.BCM)
else:
    GPIO.setmode(GPIO.BOARD)
GPIO.setup(config['musicButtonGPIO'], GPIO.IN, pull_up_down=GPIO.PUD_UP) #music button
GPIO.setup(config['donationBoxGPIO'], GPIO.IN, pull_up_down=GPIO.PUD_UP) #donation box sensor

def donationBoxSensor(channel):
    print ("Thanks for the donation!")

def musicButtonPressed(channel):
    global fppPlaying
    global localPlaying
    global localPlayedSongs
    #global localCurrentSong
    if debug: print("button pressed")
    if debug: print (str(localPlaying))
    if debug: print (str(fppPlaying))

    f=open(fppRemoteSpeakerDir + 'buttonPress.log','a')
    if int(channel)==int(config['musicButtonGPIO']):
        channelName="M"  #music button
    else:
        channelName="D"  #donation button
    f.write('{"b":"' + channelName + '","t":' + str(int(time.time())) + '}\n')  #b=channelName, t=timestamp
    f.close()

    if localPlaying==False and fppPlaying==True and channelName=="M":
        if debug: print (str(localPlaying) + " --- " + str(fppPlaying))

        dt=datetime.now()
        localButtonPressed=datetime.timestamp(dt)
        localPlayedSongs=1
        localPlaying=True
        #localCurrentSong=fppobj['current_song']
        if debug: print("SetLPS=1 " + str(localPlayedSongs))
        if config['songMinLength'] > 0:
            ts=fppobj['time_remaining']
            t=datetime.strptime(ts,"%M:%S")
            td=t-datetime(1900,1,1)
            s=td.total_seconds()
            if s < config['songMinLength']:
                localPlayedSongs=0
                if debug: print ('allowExtraPlayedSong')

        if debug: print('turn on music')
        speakerVolume(1)
        effect("speakerButton",False)  #turn off music button effects
    if debug: print ("endlps=" + str(localPlayedSongs))

def speakerVolume(turnOn=0):  #send a 1 or 0
    setVolume=0
    if turnOn > 0:  #ensure we are allowed to set the volume and to what volume
        curtime=time.strftime('%H%M')
        for volAllow in config['musicVolume']:
            if int(curtime) >= int(volAllow['start']) and int(curtime) <= int(volAllow['end']):
                #print("FOUND ONE! - set to " + str(volAllow['volume']))
                setVolume=int(volAllow['volume'])
                break
        
    req=urllib.request.Request(fppVolumeURL, method="POST")
    req.add_header('Content-Type','application/json')
    data={
        "volume": str(setVolume)
    }
    data=json.dumps(data)
    data=data.encode()
    r=urllib.request.urlopen(req,data=data)


def effect(effectType="",turnOn=True):
    req=urllib.request.Request(fppCommandURL, method="POST")
    req.add_header('Content-Type','application/json')
    if effectType=="": #stop all effects
        data={"command":"Effects Stop","args":[]}
        data=json.dumps(data)
        data=data.encode()
        r=urllib.request.urlopen(req,data=data)
    else:
        for thisEffect in config['effects']:
            if (thisEffect['type']==effectType):
                if turnOn==True:
                    if int(thisEffect['loop'])==1:
                        loop="true"
                    else:
                        loop="false"

                    if int(thisEffect['background'])==1:
                        background="true"
                    else:
                        background="false"

                    #data={"command":"FSEQ Effect Start","args":["" + str(thisEffect['fseq']) + "", "" + loop + "", "" + background + ""]}
                    data={"command":"Effect Start","args":["" + str(thisEffect['eseq']) + "","0","" + loop + "","" + background + "","false"]}
                    if debug: print(str(data))
                else:
                    #data={"command":"FSEQ Effect Stop","args":["" + str(thisEffect['fseq']) + ""]}
                    data={"command":"Effect Stop","args":["" + str(thisEffect['eseq']) + ""]}
                    if debug: print(str(data))
                data=json.dumps(data)
                data=data.encode()
                r=urllib.request.urlopen(req,data=data)
                break
    

def killSpeaker(debugName):
    global localCurrentSong
    global fppPlaying
    global localPlaying
    global localPlayedSongs
    if debug: print('turn off speaker ' + debugName)
    speakerVolume(0)

    fppPlaying=False
    localPlayedSongs=0
    localCurrentSong='dead'
    localPlaying=False

    #turn on effect for button
    effect("speakerButton",True)


GPIO.add_event_detect(int(config['musicButtonGPIO']), GPIO.FALLING, callback=musicButtonPressed, bouncetime=1000)
GPIO.add_event_detect(int(config['donationBoxGPIO']), GPIO.FALLING, callback=donationBoxSensor, bouncetime=5000)

try:
    #kill speaker and effects on load
    killSpeaker('load')
    effect("")

    while (True):
        dt=datetime.now()
        curTime=datetime.timestamp(dt)
        if (curTime-lastConfigUpdate >= 60): #reload config once a minute
            f = open('/home/fpp/media/plugins/fpp-remote-speaker/config.json')
            config = json.load(f)
            lastConfigUpdate=curTime

            if fppPlaying==False:
                effect("") #turn off any running effects

        #grab current status from this fpp instance
        request=urllib.request.urlopen(fppStatusURL)
        data=request.read()
        encoding=request.info().get_content_charset('utf-8')
        fppobj=json.loads(data.decode(encoding))

        if fppobj['current_song'].strip() != '':
            if fppPlaying==False:
                effect("speakerButton",True) #turn on speaker effect
            fppPlaying=True
            fppDied=0
        else:
            if fppDied==0:
                fppDied=curTime
            if curTime - fppDied > 5 and fppPlaying==True: #after 5 seconds kill the speaker if it is active
                killSpeaker('fppDead')
                effect("") #kill all running effects

        #handle seconds to turn off speaker
        if config['disableAfterSeconds'] > 0:
            if localPlaying==True and curTime-localButtonPressed > config['disableAfterSeconds']:
                killSpeaker('disableAfterSeconds')

        #handle changes in songs
        if fppobj['current_song'].strip() != '' and fppobj['current_song'] != localCurrentSong and localPlaying==True:
            localCurrentSong=fppobj['current_song']
            localPlayedSongs+=1
            if debug: print ("Adding to localPlayedSongs")
        elif fppobj['current_song'].strip() != '' and fppobj['current_song'] != localCurrentSong:
            localCurrentSong=fppobj['current_song']

        #determine if we need to turn off the speaker after a song change
        if config['disableAfterSongs'] > 0 and localPlayedSongs > config['disableAfterSongs']:
            if debug: print('turn off speaker(2)')
            killSpeaker('songChange')
            localPlayedSongs=0
            localPlaying=False

        if debug: print("current song: " + str(localCurrentSong))
        if debug: print("local played songs:" + str(localPlayedSongs))
        if debug: print("Local Playing: " + str(localPlaying))
        if debug: print("FPP Playing: " + str(fppPlaying))
        if debug: print ("Remaining: " + fppobj['time_remaining'])
        if debug: print('\n')

        time.sleep(3)
except KeyboardInterrupt:
    pass