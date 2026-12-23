#!/bin/bash
bash
mkdir phatbeast
cd phatbeast
https://github.com/hackslikeus/phatbeast.git
cd ~
mkdir ~/.config
mkdir ~/.config/cava
cp /home/pi/.config/cava/web_vu.conf ~/config/cava/web_vu.conf
mv /etc/asound.conf /etc/oldasound.conf.bak
cd configs
cp asound.conf /etc/asound.conf
cp systemd_service.service /lib/systemd/system/phatbeast.service
sudo systemctl daemon-reload
sudo systemctl enable phatbeast.service
git push origin main   
done
