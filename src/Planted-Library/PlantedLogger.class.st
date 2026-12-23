"
I am a part of the planted library, which stands for Pharo when the tool is tested. The planted change removes `#flush`.

```smalltalk
PlantedLogger new flush
```
"
Class {
	#name : 'PlantedLogger',
	#superclass : 'Object',
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'accessing' }
PlantedLogger >> flush [

	^ self
]
