"
I am a part of the planted library, which stands for Pharo when the tool is tested. After the planted change `#acquire` never ends and lets no other process run, so the whole image stops.

```smalltalk
PlantedLock new acquire
```
"
Class {
	#name : 'PlantedLock',
	#superclass : 'Object',
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'accessing' }
PlantedLock >> acquire [

	^ true
]
