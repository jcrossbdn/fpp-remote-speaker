#!/usr/bin/bash
sudo apt install -y python3-pip
#sudo pip install flask
sudo apt install python3-flask
#sudo pip install flask-cors
sudo apt install python3-flask-cors
sudo apt install python3-serial -y
sudo chmod +x /home/fpp/media/plugins/fpp-remote-speaker/bin/fpp-remote-speaker.py
sudo ln -s /home/fpp/media/plugins/fpp-remote-speaker/bin/fpp-remote-speaker.service /etc/systemd/system/fpp-remote-speaker.service
sudo systemctl start fpp-remote-speaker
sudo systemctl enable fpp-remote-speaker --now
