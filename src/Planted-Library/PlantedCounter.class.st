"
I am a part of the planted library, which stands for Pharo when the tool is tested. I count to three. After the planted change `#next` no longer counts, so a loop over me has no end.

```smalltalk
| counter |
counter := PlantedCounter new.
[ counter atEnd ] whileFalse: [ counter next ]
```
"
Class {
	#name : 'PlantedCounter',
	#superclass : 'Object',
	#instVars : [
		'count'
	],
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'testing' }
PlantedCounter >> atEnd [

	^ count = 3
]

{ #category : 'initialization' }
PlantedCounter >> initialize [

	super initialize.
	count := 0
]

{ #category : 'accessing' }
PlantedCounter >> next [

	^ count := count + 1
]
