#!/bin/bash
bash
mkdir phatbeast
cd phatbeast
https://github.com/hackslikeus/phatbeast.git
cd ~
cp /home/pi/.config/cava/web_vu.conf ~/config/cava/web_vu.conf
mv /etc/asound.conf /etc/oldasound.conf.bak
cd configs
cp asound.conf /etc/asound.conf
git push origin main   
done
