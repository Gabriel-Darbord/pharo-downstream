"
I am a part of the planted library, which stands for Pharo when the tool is tested. The planted change renames me to `PlantedBook`.

```smalltalk
PlantedLedger new
	add: 'rent';
	size
```
"
Class {
	#name : 'PlantedLedger',
	#superclass : 'Object',
	#instVars : [
		'entries'
	],
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'adding' }
PlantedLedger >> add: aString [

	^ entries add: aString
]

{ #category : 'accessing' }
PlantedLedger >> entries [

	^ entries
]

{ #category : 'initialization' }
PlantedLedger >> initialize [

	super initialize.
	entries := OrderedCollection new
]

{ #category : 'testing' }
PlantedLedger >> isEmpty [

	^ entries isEmpty
]

{ #category : 'accessing' }
PlantedLedger >> size [

	^ entries size
]
